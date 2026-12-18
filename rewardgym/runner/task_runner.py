from __future__ import annotations

import warnings

import numpy as np

from ..environments import RenderEnv
from ..protocols import AgentProtocol, LoggerProtocol, WindowProtocol
from ..render.backends import setup_stimulus
from ..render.stimulus_definitions import StimulusDefinition, TextDefinition
from ..tasks import get_configs
from ..validation import check_availability
from .plugins import (
    apply_plugins,
    break_point,
    draw_response_reminder,
)
from .runner_functions import RunnerContext, update_trials


def simple_rt_simulation(agent: AgentProtocol, env: RenderEnv, obs: int, info: dict):
    key = agent.get_action(obs, info["action-layout"].avail_actions)
    probs = agent.get_probs(obs, info["action-layout"].avail_actions)
    probs = probs[key]

    if env.name in ["gonogo", "robotfactory"]:
        rt_extra = key * 2.0
    else:
        rt_extra = 0

    return key, (1 - probs) / 2 + rt_extra


def run_task(
    env: RenderEnv,
    logger: LoggerProtocol | None = None,
    win: WindowProtocol | None = None,
    settings: None | dict = None,
    stimulus_state: int | None = 111,
    agent: AgentProtocol | None = None,
    n_episodes: int | None = None,
    break_countdown_limit: int = 30,
    break_setting: StimulusDefinition | None = None,
    reminder_setting: StimulusDefinition | None = None,
    strict_execution: bool = False,
):
    if settings is None and check_availability(env.name, "task", fail=False):
        settings = get_configs(env.name)(stimulus_state)
    else:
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
        n_episodes = settings.get("ntrials", 0)

    run_context = RunnerContext(settings=settings, n_episodes=n_episodes)

    response_reminder = setup_stimulus(win, env.context.stimuli, reminder_setting)
    break_text = setup_stimulus(win, env.context.stimuli, break_setting)

    for episode in range(run_context.n_episodes):
        done = False

        logger.update_trial_info(
            trial=run_context.episode,
            start_position=0,
            misc="n/a",
        )

        apply_plugins(
            plugins=plugins,
            entry_point="pre-trial",
            env=env,
            run_context=run_context,
            strict_validation=strict_execution,
        )

        update_trials(run_context.settings, env, episode)

        logger.set_trial_time()
        logger.update_trial_info(
            trial_type=settings["condition"][episode],
        )

        obs, info = env.reset(0, condition=run_context.current_condition)

        while not done:
            if env.pending is not None and env.is_simulation:
                if agent is not None:
                    if hasattr(agent, "get_rt_action") and callable(
                        agent.get_rt_action
                    ):
                        action, rt = agent.get_rt_action(
                            obs, info["action-layout"].avail_actions
                        )
                    else:
                        action, rt = simple_rt_simulation(agent, env, obs, info)
                else:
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
                run_context=run_context,
                strict_validation=strict_execution,
            )

            next_obs, reward, terminated, truncated, info = env.step(env.action)
            run_context.actions.append(env.previous_action)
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
            run_context=run_context,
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
