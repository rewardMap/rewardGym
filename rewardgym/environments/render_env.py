from __future__ import annotations

from collections import defaultdict
import warnings

import numpy as np

from ..protocols import ClockProtocol, InputProtocol, LoggerProtocol
from ..render import EnvironmentContext, StepContext
from ..render.routines import BaseRoutine
from .base_env import BaseEnv
from .env_parts import ResponsePending


class RenderEnv(BaseEnv):
    def __init__(
        self,
        environment_graph: dict,
        reward_locations: dict,
        render_backend: str = "psychopy",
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
            Additional information, that should be associated with a node, by default defaultdict(int). Render frame
            will render information in the info_dict, which is associated with a node and a dictionary with the
            key "render". E.g. 0: {"render": [PresentationRoutine(), ...]}.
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

        if info_dict is None:
            info_dict = defaultdict(int)

        super().__init__(
            environment_graph=environment_graph,
            reward_locations=reward_locations,
            render_backend=render_backend,
            info_dict=info_dict,
            random_state=random_state,
            name=name,
            n_actions=n_actions,
            reduced_actions=reduced_actions,
        )

        self.is_setup = False
        self.action = None
        self.pending = None
        self.reaction_time = None
        self.previous_action = None
        self.remainder = 0
        self.context = None

    def setup(
        self,
        window=None,
        logger: LoggerProtocol | None = None,
        input_handler: InputProtocol | None = None,
        clock: ClockProtocol | None = None,
        force_setup: bool = False,
    ):
        """
        Setup the environment for rendering. Sets up the necessary contexts
        including loggers, clocks, windows, rendering, and response
        collection classes. If arguments are not provided, default settings
        are being used.
        If the environment is already setup, nothing will happen, except a new
        setup is being forced.

        Parameters
        ----------
        window : _type_, optional
            Window class, usually the object stimuli will be presented on. Needs
            rewardgym specific objects or a window object from psychopy, by default None
        logger : LoggerProtocol | None, optional
            The logger which should be used with the experiment, by default None
        input_handler : InputProtocol | None, optional
            An input_handler, by default None
        clock : ClockProtocol | None, optional
            A clock, needs to have reset and getTime methods, by default None
        force_setup : bool, optional
            Repeat the setup for an excisting RenderEnv object, recreating
            all context classes, by default False
        """
        if self.is_setup and not force_setup:
            warnings.warn(
                "Environment is already setup. Doing nothing. If you want to "
                "force a recreation of contexts and stimulis use 'force_setup=True'."
            )
            return

        self.context = EnvironmentContext(
            window=window,
            logger=logger,
            input_handler=input_handler,
            mode=self.render_backend,
            random_state=self.random_state,
            clock=clock,
        )

        for node in self.graph:
            if "render" in self.info_dict[node]:
                for stim in self.info_dict[node]["render"]:
                    if not stim.is_setup or force_setup:
                        stim.setup(self.context)

        self.is_setup = True

    def _render_frame(self, info: dict) -> None:
        """
        Renders a "frame", which here means, the stimuli that are included
        in the info_dict list associated with a given node or until a "requires_response"
        routine should be displayed. If a "requires_response" routine is found, the
        loop is interrupted and the routine is stored in self.pending.

        Parameters
        ----------
        info : dict
            Additional information, that should be associated with a node, by default defaultdict(int)
        """
        self.previous_action = self.action
        self.action = None
        self.pending = None

        self.context.logger.update_trial_info(
            current_location=self.agent_location, avail_actions=info["avail-actions"]
        )

        current_step = StepContext(
            env_context=self.context,
            location=self.agent_location,
            condition=self.condition,
            total_reward=self.cumulative_reward,
            reward=self.reward,
            previous_action=self.previous_action,
            reaction_time=self.reaction_time,
            info=info,
            tracker=self.tracker,
        )

        if not self.is_setup:
            raise RuntimeError(
                "You have to setup the environment first, using env.setup()"
            )

        if "render" not in info:
            pass
        else:
            for n, disp in enumerate(info["render"]):
                if not disp.returns_action:
                    disp.present(current_step)
                elif disp.requires_response:
                    self.pending = ResponsePending(index=n, step=current_step)
                    break
                else:
                    out = disp.present(current_step)
                    action, add_remainder = self._check_output(out, info)
                    self.action = action
                    self.remainder += add_remainder

    def get_pending_action(self):
        if self.pending is None:
            return self.action, self.remainder

        info = self.pending.step.info

        for disp in info["render"][self.pending.index :]:
            if disp.returns_action:
                out = disp.present(self.pending.step)
                action, add_remainder = self._check_output(out, info)
                self.action = action
                self.remainder += add_remainder
            else:
                disp.present(self.pending.step)

        self.pending = None

        return self.action, self.remainder

    @staticmethod
    def _check_output(
        response_out: tuple[int, float] | None, info: dict
    ) -> tuple[int | None, float]:
        """
        Checks the output of response routines and converts if necessary.
        Assumes a response_out tuple, which contains an integer action (in action
        not in graph-action space) and transforms it to the relevant graph-action.
        And keeps track of the remainder of the routine. The remainder is the
        time between the response the assumed duration of the response window.

        Parameters
        ----------
        response_out : tuple[int, float] | None
            A response routine's output. Tuple of action, remainder time.
        info : dict
           Environment info dict,

        Returns
        -------
        tuple[int | None, float]
            Action converted to graph action and the remainder.

        """
        if response_out is None:
            return None, 0

        action, remainder = response_out

        add_remainder = 0 if remainder is None else remainder

        if action is None:
            return None, add_remainder

        graph_action = info["action-layout"].action_to_graph[action]

        if graph_action not in info["avail-actions"]:
            return None, add_remainder

        return graph_action, add_remainder

    def close(self) -> None:
        """
        Calls context.window and context.logger close methods, quitting the
        experiment.
        """
        if self.context.window is not None:
            self.context.window.close()

        if self.context.logger is not None:
            self.context.logger.close()

    def reset(
        self,
        agent_location: int = 0,
        condition: dict | None = None,
    ) -> tuple[int | np.array, dict]:
        """
        Resets the environment to the start location (default 0) or any
        other position provided. A condition dictionary can be provided.

        Resets self.action and self.remainder.

        Parameters
        ----------
        agent_location : int, optional
            The starting location for the agent, by default 0
        condition : dict | None, optional
            The dictionary encoding the condition of the current trial, by default None

        Returns
        -------
        tuple[int | np.array, dict]
            Returns the next observation and info about the next step.
        """
        self.action = None
        self.remainder = 0

        observation, info = super().reset(agent_location, condition)
        return observation, info

    def simulate_response(self, action: int, rt: float) -> bool:
        """
        Helper function to simulate responses using the context's input-handler.
        It takes an action in graph-space (e.g. what the agent would be returning)
        and submits the `physical` key that one would need to press to the
        input-handler (if the input-handler has a 'add_response' method).

        Parameters
        ----------
        action : int
            The action that should be injected and converted to a key.
        rt : float
            The reaction time for the action.

        Returns
        -------
        bool
            Return True if response was successfully added to handler. False
            otherwise. Raises error, if action or rt are None.
        """
        if not hasattr(self.context.input_handler, "add_response"):
            return False

        if self.pending is None:
            return False

        if action is None or rt is None:
            raise ValueError(
                "Simulated responses require both a not None 'action' and 'rt' input!"
            )

        routine = self.pending_routine

        if rt > routine.duration:
            return False

        layout = self.pending.step.info["action-layout"]
        layout.add_keys(routine.key_dict)
        if layout.graph_to_key[action]:
            key = layout.graph_to_key[action][0]
            self.context.input_handler.add_response(key, rt)
            return True
        else:
            return False

    @property
    def pending_routine(self) -> None | BaseRoutine:
        """
        Helper property: Returns a pending routine for display or action
        injection. If there is no routine, returns None.

        Returns
        -------
        _type_
            _description_
        """
        if self.pending is None:
            return None

        return self.pending.step.info["render"][self.pending.index]
