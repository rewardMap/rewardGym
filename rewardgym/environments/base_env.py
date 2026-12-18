from __future__ import annotations

try:
    from gymnasium import Env
    from gymnasium.spaces import Discrete
except ModuleNotFoundError:
    from ..stubs import Discrete, Env

import numpy as np

from ..utils import check_random_state
from ..validation import check_availability
from .env_parts import ActionLayout, EnvironmentTracker


class BaseEnv(Env):
    """
    The basic environment class for the rewardGym module.
    """

    def __init__(
        self,
        environment_graph: dict,
        reward_locations: dict,
        render_backend: str | None = None,
        info_dict: dict | None = None,
        random_state: int | np.random.Generator = 1000,
        name: str | None = None,
        n_actions: int | None = None,
        reduced_actions: int | None = None,
    ):
        """
        The core environment used for modeling and in part for displays.

        Parameters
        ----------
        environment_graph : dict
            The main graph showing the association between states and actions.
        reward_locations : dict
            Which location in the graph are associated with a reward.
        render_backend : str, optional
            Not implemented in BaseEnv, but used for RenderEnv, keep as None.
        info_dict : dict, optional
            Additional information, that should be associated with a node, by default defaultdict(int)
        random_state : Union[int, np.random.Generator], optional
            The random_state associated with the environment, creates a generator, by default 1000
        name: str, optional
            Name of the environment
        n_actions: int, optional
            The number of actions available to the agent.
        reduced_actions: int, optional
            If he action spaces are smaller than the number of actions in the graph / state.
            It's mostly a tool to simplify modeling, e.g. in the risk-sensitive task there are 5 potential options,
            but only two are on the screen at one time.
        """

        # It should be possible to use wrapper for one-hot, so no box and other handling necessary (might need an
        # implementation though).

        if n_actions is None:
            self.n_actions = max(
                [len(i) for i in environment_graph.values()]
            )  # Approach for action spaces, not sure if great
        else:
            self.n_actions = n_actions

        self.n_states = len(
            environment_graph
        )  # Assuming nodes are states (different from neuro-nav)
        self.action_space = Discrete(self.n_actions)
        if reduced_actions is None:
            self.reduced_actions = self.n_actions
        else:
            self.reduced_actions = reduced_actions

        self.observation_space = Discrete(self.n_states)

        self.random_state = check_random_state(random_state)
        reward_locations = reward_locations.copy()
        self.reward_relations = reward_locations.pop("reward_relations", [])
        self.reward_locations = reward_locations

        if info_dict is None:
            info_dict = {}

        self.info_dict = info_dict

        self.graph = environment_graph
        self.full_graph, self.skip_nodes = self._unpack_graph(self.graph)

        for ke in self.graph:
            if ke not in self.info_dict:
                self.info_dict[ke] = {}

        self.agent_location = None

        self.cumulative_reward = 0

        self.rendering = False
        if render_backend is not None:
            self.rendering = check_availability(render_backend, "backend")

        self.render_backend = render_backend
        self.window = None
        self.clock = None
        self.reward = None
        self.condition = None

        self.name = name
        self.tracker = EnvironmentTracker()

    def _get_obs(self) -> int:
        """
        Method to transform the observation, here it is just returning the
        agent's location.

        Returns
        -------
        int
            Location of the agent.
        """
        return (
            self.agent_location
        )  # needs to have some other implementation for one hot, I fear

    def _get_info(self) -> dict:
        """
        Returns the info stored in self.info_dict for the agent's current location.

        Returns
        -------
        dict
            Info dict at current node
        """
        node_info_dict = self.info_dict[self.agent_location]
        node_info_dict["skip-node"] = self.skip_nodes[self.agent_location]

        if self.condition is None:
            avail_actions = list(self.full_graph[self.agent_location].keys())
        elif self.agent_location in self.condition:
            avail_actions = list(self.condition[self.agent_location].keys())
        else:
            avail_actions = list(self.full_graph[self.agent_location].keys())

        node_info_dict["avail-actions"] = avail_actions
        node_info_dict["action-layout"] = ActionLayout(avail_actions)

        node_info_dict["obs"] = self.agent_location

        return node_info_dict

    def reset(
        self, agent_location: int = 0, condition: dict | None = None
    ) -> tuple[int | np.array, dict]:
        """
        Resetting the environment, moving everything to start.
        Using conditions and agent_locations to specify task features. If the
        position in the graph is a skip node, a step will be performed.

        Parameters
        ----------
        agent_location : int, optional
            Where in the graph the agent should be placed, by default None
        condition : int, optional
            Setting a potential condition for the trial, by default None

        Returns
        -------
        Tuple[Union[int, np.array], dict]
            The observation at that node in the graph and the associated info.
        """

        if self.agent_location is None:
            self.agent_location = 0
        else:
            self.agent_location = agent_location

        if condition is not None:
            self.condition = condition
        elif self.reduced_actions < len(self.full_graph[self.agent_location]):
            locs = self.random_state.choice(
                list(self.full_graph[self.agent_location].keys()), size=self.n_actions
            )
            self.condition = {
                self.agent_location: {
                    i: self.full_graph[self.agent_location][i] for i in locs
                }
            }
        else:
            self.condition = None

        self.reward = 0

        observation = self._get_obs()
        self.tracker.start_episode()
        self.tracker.add_step(obs=observation)

        info = self._get_info()
        if self.rendering:
            self._render_frame(info)

        if info["skip-node"]:
            observation, _, _, _, info = self.step(info["avail-actions"][0])

        return observation, info

    def step(
        self, action: int | None = None
    ) -> tuple[int | np.array, int, bool, bool, dict]:
        """
        Stepping through the graph - acquire a new observation in the graph.

        Parameters
        ----------
        action : int, optional
            the action made by an agent, by default None

        Returns
        -------
        Tuple[Union[int, np.array], int, bool, bool, dict]
            The new observation, the reward associated with an action, if the
            episode is terminated, if the episode has been truncated (False),
            and the new observation's info.
        """

        if self.condition is not None and self.agent_location in self.condition:
            current_graph = self.condition[self.agent_location]

        else:
            current_graph = self.full_graph[self.agent_location]

        next_position = self._transition(action=action, current_graph=current_graph)

        self.agent_location = next_position

        terminated = len(self.graph[next_position]) == 0

        self.reward = self._reward_handling()

        observation = self._get_obs()
        self.tracker.finalize_step(
            reward=self.reward, next_obs=observation, action=action
        )

        if not terminated:
            self.tracker.add_step(obs=observation)

        info = self._get_info()

        self.cumulative_reward += self.reward

        if self.rendering:
            self._render_frame(info)

        return observation, self.reward, terminated, False, info

    def _render_frame(self, info: dict):
        """
        Rendering method, not implemented for BaseEnvironment.

        Parameters
        ----------
        info : dict
            info associate with an observation.

        Raises
        ------
        NotImplementedError
            BaseEnv does not allow for rendering.
        """
        raise NotImplementedError("Not implemented in basic environments")

    def add_info(self, new_info: dict) -> None:
        self.info_dict.update(new_info)

    @staticmethod
    def _unpack_graph(graph):
        """
        Unpacks the environment graph into the full format separating dummy nodes.

        Parameters
        ----------
        graph : dict
            The original environment graph dictionary.

        Returns
        -------
        tuple of dict
            A tuple containing two dictionaries:
            - full_graph: dict
                The transformed environment graph.
            - skip_nodes: dict
                A dictionary indicating which nodes have the 'skip' attribute.
        """
        full_graph = {}
        skip_nodes = {}

        for node, content in graph.items():
            full_graph[node] = {}
            if isinstance(content, dict):
                for sub_key, sub_value in content.items():
                    if sub_key == "skip":
                        skip_nodes[node] = sub_value
                    else:
                        full_graph[node][sub_key] = sub_value
                        skip_nodes[node] = False
            else:
                skip_nodes[node] = False
                if isinstance(content, tuple):
                    sub_nodes, weight = content
                    full_graph[node][0] = (sub_nodes, weight)
                    if len(sub_nodes) > 1:
                        for idx, sub_node in enumerate(sub_nodes[1:], start=1):
                            full_graph[node][idx] = (
                                [sub_node] + sub_nodes[:idx],
                                weight,
                            )
                elif isinstance(content, list):
                    for idx, sub_node in enumerate(content):
                        full_graph[node][idx] = sub_node
                else:
                    full_graph[node][0] = content

        return full_graph, skip_nodes

    def _transition(self, action, current_graph):
        if action not in current_graph:
            return self.agent_location

        if isinstance(current_graph[action], tuple):
            stochasticity = current_graph[action][1]

            if self.random_state.random() <= stochasticity:
                return current_graph[action][0][0]

            possible_locs = current_graph[action][0][1:]
            return self.random_state.choice(possible_locs)

        return current_graph[action]

    def _reward_handling(self):
        reward = 0

        if self.condition is not None and "reward" in self.condition:
            reward = self.condition.get("reward")
        elif self.agent_location in self.reward_locations:
            reward = self.reward_locations[self.agent_location]()

        for relation in self.reward_relations:
            relation.apply(
                current_node=self.agent_location, reward_locations=self.reward_locations
            )

        return reward

    def clear_tracker(self, reset: bool = False):
        """
        Clear list of steps in tracker class, or reset the entire tracker.

        Parameters
        ----------
        reset : bool, optional
            If the tracker should be hard reset, by default False
        """
        if not reset:
            self.tracker.clear_steps()
        else:
            self.tracker.reset()

    @property
    def is_simulation(self) -> bool:
        """
        If the environment is in simulation or render mode. Returns True if
        "simulation" or "headless" are part of render_backend or
        render_backend is None.

        Returns
        -------
        bool
            If the backend should be run in simulation mode.
        """
        if self.render_backend is None:
            return True

        return "simulation" in self.render_backend or "headless" in self.render_backend
