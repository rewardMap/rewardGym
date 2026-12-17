from __future__ import annotations

import warnings

import numpy as np

from ..render.backends import setup_stimulus
from ..render.stimulus_definitions import StimulusDefinition, TextDefinition
from ..tasks import get_configs
from .plugins import (
    apply_plugins,
    break_point,
    draw_response_reminder,
)
from ..environments import RenderEnv
from ..utils import check_random_state
from ..protocols import LoggerProtocol, WindowProtocol, AgentProtocol
from ..validation import UnknownTaskError
from dataclasses import dataclass


@dataclass(kw_only=True)
class RunnerContext:
    add_remainder: bool = False
    episode: int = 0
    settings: dict | None = None
    n_episodes: int = 0

    def __post_init__(self):
        if self.settings is None:
            self.settings = {}

        self.conditions = self.settings.get("condition", None)
        self.condition_dict = self.settings.get("condition_dict", None)

    def validate_conditions(self):
        if (self.conditions is not None) and len(self.conditions) < self.n_episodes:
            raise ValueError("Less conditions than maximum number of episodes!")

    @property
    def current_condition_name(self):
        if self.conditions is None:
            return None
        else:
            return self.conditions[self.episode]

    @property
    def current_condition(self):
        if self.condition_dict is None:
            return None
        else:
            return self.condition_dict[self.current_condition_name]

    def validate_counter(self):
        if self.episode > self.n_episodes:
            raise ValueError(
                f"Episode {self.episode} exceeds the maximum number of {self.n_episodes}"
            )

    def __setattr__(self, name, value):
        if name == "episode":
            self.validate_counter()
        super().__setattr__(name, value)


def simple_rt_simulation(agent: AgentProtocol, env: RenderEnv, obs: int, info: dict):
    key = agent.get_action(obs, info["action-layout"].avail_actions)
    probs = agent.get_probs(obs, info["action-layout"].avail_actions)
    probs = probs[key]

    if env.name in ["gonogo", "robotfactory"]:
        rt_extra = key * 2.0
    else:
        rt_extra = 0

    return key, (1 - probs) / 2 + rt_extra


def update_trials(settings: dict, env: RenderEnv, episode: int):
    # Update timings
    if settings["update"] is not None and len(settings["update"]) > 0:
        for k in settings["update"]:
            for jj in env.info_dict:
                if "render" in env.info_dict[jj]:
                    for ii in env.info_dict[jj]["render"]:
                        if ii.name == k:
                            ii.duration = settings[k][episode]


def run_task(
    env: RenderEnv,
    logger: LoggerProtocol | None = None,
    win: WindowProtocol | None = None,
    settings: None | dict = None,
    random_state: int | np.random.Generator | None = 111,
    agent=AgentProtocol | None,
    n_episodes: int | None = None,
    break_countdown_limit: int = 30,
    break_setting: StimulusDefinition | None = None,
    reminder_setting: StimulusDefinition | None = None,
    strict_execution: bool = False,
):
    if random_state is None:
        random_state = env.random_state
    else:
        random_state = check_random_state(random_state)

    if settings is None:
        try:
            settings = get_configs(env.name)(random_state)
        except UnknownTaskError:
            settings = {}

        if strict_execution:
            warnings.warn(
                "Executing in strict mode and settings are None. Some plugins are expected to fail!"
            )

    if win is None:
        win = env.context.win

    if logger is None:
        logger = env.context.logger

    if break_setting is None:
        break_setting = TextDefinition(
            text="Have a break!", color=[1, 1, 1], pos=(0, 100), height=25, name="break"
        )

    if reminder_setting is None:
        reminder_setting = TextDefinition(
            text="Please respond faster!",
            color=[1, 1, 1],
            pos=(0, 100),
            height=25,
            name="reminder",
        )

    plugins = {}

    if "plugins" in env.info_dict:
        plugins.update(env.info_dict["plugins"])
    else:
        warnings.warn(
            "No plugins were provided for the environment.",
            category=UserWarning,
            stacklevel=2,
        )

    if n_episodes is None:
        n_episodes = settings["ntrials"]

    response_reminder = setup_stimulus(win, env.context.stimuli, reminder_setting)
    break_text = setup_stimulus(win, env.context.stimuli, break_setting)

    actions = []
    print(env.name)
    for episode in range(n_episodes):
        done = False

        logger.update_trial_info(
            trial=episode,
            start_position=0,
            misc="n/a",
        )

        apply_plugins(
            plugins=plugins,
            entry_point="pre-trial",
            env=env,
            settings=settings,
            episode=episode,
            actions=actions,
            strict_validation=strict_execution,
        )

        update_trials(settings, env, episode)

        logger.set_trial_time()
        logger.update_trial_info(
            trial_type=settings["condition"][episode],
        )

        obs, info = env.reset(
            0, condition=settings["condition_dict"][settings["condition"][episode]]
        )

        while not done:
            if env.pending is not None:
                if agent is not None:
                    if hasattr(agent, "get_rt_action") and callable(
                        agent.get_rt_action
                    ):
                        action, rt = agent.get_rt_action(
                            obs, info["action-layout"].avail_actions
                        )
                    else:
                        action, rt = simple_rt_simulation(agent, env, obs, info)
                elif env.is_simulation:
                    action = np.random.choice(
                        env.pending.step.info["action-layout"].avail_actions
                    )
                    rt = env.pending_routine.duration / 2

                env.simulate_response(int(action), rt)

            env.get_pending_action()

            if env.action is None and agent is None:
                done = draw_response_reminder(
                    context=env.context, text_update=response_reminder
                )

            apply_plugins(
                plugins=plugins,
                entry_point="post-action",
                env=env,
                settings=settings,
                episode=episode,
                actions=actions,
                strict_validation=strict_execution,
            )

            next_obs, reward, terminated, truncated, info = env.step(env.action)
            actions.append(env.previous_action)
            logger.current_location = env.agent_location

            done = terminated or truncated
            # TODO check if this should be action, not previous action!
            if agent is None:
                if env.previous_action is None and not done:
                    done = draw_response_reminder(env.context, response_reminder)

            elif not (done and env.previous_action is None):
                agent.update(
                    obs, env.previous_action, reward, terminated, next_obs, info=info
                )
                obs = next_obs

        apply_plugins(
            plugins=plugins,
            entry_point="post-trial",
            env=env,
            settings=settings,
            episode=episode,
            actions=actions,
            strict_validation=strict_execution,
        )

        logger.log_event(
            {
                "event_type": "trial-end",
                "total_reward": env.cumulative_reward,
                "reward": env.reward,
            },
        )

        break_point(
            env.context,
            text_update=break_text,
            settings=settings,
            episode=episode,
            countdown_cutoff=break_countdown_limit,
        )

    return logger, env, agent
