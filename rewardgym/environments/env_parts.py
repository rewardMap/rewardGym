from collections import defaultdict
from dataclasses import dataclass, fields
from typing import Any
from numpy.typing import NDArray
from ..render.contexts import StepContext


@dataclass
class ActionLayout:
    """
    This class contains and creates the different level mappings in the
    toolbox.
    The first mapping is from available actions to exposed actions.
    To recap the graph:
    A non terminal node is associated with a list of follow nodes, which
    are indexed by their list position.
    E.g. 0: [1, 2], indicates that action 0 goes to state 1  and action
    1 goes to state 2.
    In most cases, the graph-action maps directly to the agents actions.
    E.g. agent issues 0 -> 0 in the graph space.
    There are environments, where the action space is reduced:
    E.g. 0: [1, 2, 3, 4], but only two actions are available (for example
    only two choices). So a mapping might be 0 -> 3, 1 -> 1 (if [3, 1] are available).

    self.graph_to_action does the mapping 3 -> 0 and self.action_to_graph the
    mapping 0 -> 3.

    Adding a key-dictionary introduces the mapping of the agent, as index in the available
    action list: {left: 0, right: 1}.

    self.graph_to_key, takes one from 3 -> [left], self.key_to_graph from left -> 3.
    self.action_to_key takes one from 0 -> [left] and self.key_to_action is only a more
    verbose mapping of left -> 0 and right -> 1.
    Pay attention to the lists.

    Parameters
    ----------
    available_actions : list[int]
        The actions available to the agent.
    """

    available_graph_actions: list[int]

    def __post_init__(self):
        self.action_to_graph = {
            n: i for n, i in enumerate(self.available_graph_actions)
        }
        self.graph_to_action = {
            i: n for n, i in enumerate(self.available_graph_actions)
        }

    def add_keys(self, key_dict: dict[str, int]):
        self.key_dict = key_dict

        self.key_to_graph = {}
        for k, v in self.key_dict.items():
            if v in self.action_to_graph:
                self.key_to_graph[k] = self.action_to_graph[v]

        self.graph_to_key = defaultdict(list)
        self.action_to_key = defaultdict(list)
        self.key_to_action = key_dict

        for k, v in self.key_dict.items():
            if v in self.action_to_graph:
                self.graph_to_key[self.action_to_graph[v]].append(k)

            self.action_to_key[v].append(k)

    @property
    def avail_actions(self):
        return [i for i in self.available_graph_actions if i is not None]


@dataclass
class Step:
    """
    Dataclass to keep track of steps in the environment - and addition to
    info for now.
    """

    events: list | None = None
    obs: Any | None = None
    next_obs: Any | None = None
    reward: Any | None = None
    action: Any | None = None
    reaction_time: Any | None = None
    episode: int | None = None
    step: int | None = None

    def __post_init__(self):
        if self.events is None:
            self.events = []


@dataclass
class Event:
    """
    Dataclass to keep track of a single event
    """

    frame: Any | None = None
    duration: Any | None = None
    reaction_time: float | None = None
    action: Any | None = None
    name: str | None = None


class EnvironmentTracker:
    def __init__(self):
        self.reset()

    def start_episode(self):
        """
        Increase episode counter by 1, sets step counter to 0.
        """
        self.episode += 1
        self.step = 0

    def add_step(self, obs: Any | None = None):
        """
        Add a new step to the tracker. Afterwards increase step counter
        by one.

        Parameters
        ----------
        obs : Any | None, optional
            The observation at this point, by default None
        """
        self.steps.append(Step(obs=obs, step=self.step, episode=self.episode))
        self.step += 1

    def add_event(
        self,
        action: int | None = None,
        frame: NDArray | None = None,
        reaction_time: float | None = None,
        duration: float | None = None,
        name: str | None = None,
    ):
        """
        Adds event information to the last step in the self.step list. Usually
        this would be information pertaining to a routine.

        Parameters
        ----------
        action : int | None, optional
            action taken by the agent or that was submitted to the environment, by default None
        frame : NDArray | None, optional
            a rendered frame, usually a 3D RGB array, by default None
        reaction_time : float | None, optional
            reaction time pertaining to the action, by default None
        duration : float | None, optional
            duration of the event, by default None
        name : str | None, optional
            name of the event, by default None
        """
        current_step = self.steps[-1]
        event = Event(
            frame=frame,
            action=action,
            reaction_time=reaction_time,
            duration=duration,
            name=name,
        )
        current_step.events.append(event)

        if event.action is not None and current_step.action is None:
            current_step.action = event.action

        if event.reaction_time is not None and current_step.reaction_time is None:
            current_step.action = event.action

    def finalize_step(
        self,
        reward: float | None = None,
        next_obs: Any | None = None,
        action: Any | None = None,
    ):
        """
        Adds additional information to the last step in the steps list.
        Usually, when the next .step is being called. Used to add next obs,
        actions and rewards.

        Parameters
        ----------
        reward : float | None, optional
            Reward outcome of the step, by default None
        next_obs : Any | None, optional
            The observation of the next step, by default None
        action : Any | None, optional
            The action that lead to next obs, by default None
        """
        current_step = self.steps[-1]
        current_step.reward = reward
        current_step.next_obs = next_obs

        if current_step.action is None and action is not None:
            current_step.action = action

    def get_field(self, step_field: str) -> list:
        """Return the values of a Step field for all steps."""

        if step_field not in Step.__dataclass_fields__:
            raise ValueError(f"{step_field} is not a step property")

        return [getattr(step, step_field) for step in self.steps]

    def get_data(self) -> dict[str, list]:
        """
        Return data from all steps in a dictionary.

        Returns
        -------
        dict[str, list]
            _description_
        """
        return {
            field.name: [getattr(step, field.name) for step in self.steps]
            for field in fields(Step)
        }

    def clear_steps(self):
        """
        Clears steps list and sets step counter to 0.
        """
        self.steps = []
        self.step = 0

    def reset(self):
        """
        Clears steps list, sets episodes back to -1 and step counter to 0.
        """
        self.clear_steps()
        self.episode = -1


@dataclass
class ResponsePending:
    index: int
    step: StepContext
