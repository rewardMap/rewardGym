from typing import ClassVar, Literal

import numpy as np
from ..environments import RenderEnv

from ..protocols import PluginProtocol
from ..validation import validate_plugin_settings
from .runner_functions import RunnerContext, update_trials


class RunnerPlugin(PluginProtocol):
    required_settings: ClassVar[list[str] | None] = None

    def __init__(self):
        pass

    def modify(self, **kwargs):
        pass


def check_plugin_entry(plugins: dict, entry_point: str):
    if plugins is None:
        return []

    if entry_point in plugins:
        return plugins[entry_point]
    else:
        return []


def apply_plugins(
    *,
    plugins: dict,
    entry_point: Literal["pre-trial", "post-action", "post-trial"],
    env: RenderEnv,
    run_context: RunnerContext,
    strict_validation: bool = False,
):
    plugin_list = check_plugin_entry(plugins=plugins, entry_point=entry_point)

    for pl in plugin_list:
        required = validate_plugin_settings(
            pl, run_context.settings, strict=strict_validation
        )
        if required:
            pl.modify(env=env, context=env.context, run_context=run_context)


class MiscUpdateMid(RunnerPlugin):
    def modify(self, *, env, context, **kwargs):
        misc = env.info_dict[1]["render"][-1].duration
        context.logger.update_trial_info(
            misc=misc,
        )


class MiscUpdateTwoStep(RunnerPlugin):
    def modify(self, *, env, context, **kwargs):
        misc = [round(ii.p, 5) for ii in env.reward_locations.values()]
        context.logger.update_trial_info(
            misc=misc,
        )


class TimeUpdateMid(RunnerPlugin):
    required_settings: ClassVar[list[str] | None] = ["reward"]

    def modify(self, *, run_context, env, **kwargs):
        episode = run_context.episode
        settings = run_context.settings
        settings["reward"][episode] = (
            settings["reward"][episode] - env.info_dict[1]["render"][-1].duration
        )


class DelayUpdateHcp(RunnerPlugin):
    required_settings: ClassVar[list[str] | None] = ["delay"]

    def modify(self, *, env, run_context, **kwargs):
        episode = run_context.episode
        run_context.settings["delay"][episode] = env.remainder
        update_trials(run_context.settings, env, episode)


class StairCaseMid(RunnerPlugin):
    required_settings: ClassVar[list[str] | None] = ["condition"]

    def __init__(self, trial_counter=0):
        self.trial_counter = trial_counter

    def modify(self, *, env, run_context: RunnerContext, **kwargs):
        if run_context.current_condition_name in ["win-large", "win-small"]:
            self.trial_counter += 1

            if (self.trial_counter % 3) == 0:
                adjustment = (
                    -0.025
                    if (np.nansum(run_context.actions) / (run_context.episode + 1))
                    < 0.4
                    else 0.025
                )
            else:
                adjustment = 0

            # Duration is at minimum 150 ms and at max 500 ms, need to only update first occurence
            # of first stimulus, as it's reused
            new_duration = env.info_dict[1]["render"][-1].duration + adjustment
            new_duration = np.max([np.min([new_duration, 0.5]), 0.20])
            env.info_dict[1]["render"][-1].duration = new_duration


class AddRemainder(RunnerPlugin):
    def modify(self, *, env, run_context, context, **kwargs):
        if env.remainder > 0 and run_context.add_remainder:
            rm_onset = context.get_time()

            env.context.render.wait(
                context=context,
                time=env.remainder,
                start=rm_onset,
                input_handler=context.input_handler,
                poll_keys=True,
            )

            context.logger.log_event(
                {"event_type": "adjusting-time", "expected_duration": env.remainder},
                onset=rm_onset,
            )


def draw_response_reminder(context, text_update, reminder_duration=1.0):
    text_update.draw()
    context.render.flip()
    reminder_onset = context.get_time()

    context.render.wait(
        context=context,
        time=reminder_duration,
        start=reminder_onset,
        poll_keys=False,
    )
    context.render.flip()

    context.logger.log_event(
        {"event_type": "reminder", "expected_duration": reminder_duration},
        onset=reminder_onset,
    )

    return True


def break_point(context, text_update, settings, episode, countdown_cutoff=30):
    if not ("breakpoints" in settings and "break_duration" in settings):
        pass

    elif (
        episode in settings["breakpoints"]
        and settings["break_duration"] < countdown_cutoff
    ):
        break_onset = context.get_time()

        context.render.wait(
            context=context,
            time=settings["break_duration"],
            start=break_onset,
            poll_keys=True,
            input_handler=context.input_handler,
        )

        context.logger.log_event(
            {"event_type": "break", "expected_duration": settings["break_duration"]},
            onset=break_onset,
        )

    elif episode in settings["breakpoints"]:
        break_onset = context.get_time()
        break_text = "Short break. Keep lying as still as possible!\n"
        while context.get_time() < (break_onset + settings["break_duration"]):
            time_left = settings["break_duration"] - (context.get_time() - break_onset)
            minutes = int(time_left / 60)
            seconds = int(time_left - minutes * 60)
            text_update.setText(break_text + f"{minutes}:{seconds:02d}")
            text_update.draw()
            context.win.flip()
            if hasattr(context.logger.clock, "advance_time"):
                context.logger.clock.advance_time(1.0)

        context.logger.log_event(
            {"event_type": "break", "expected_duration": settings["break_duration"]},
            onset=break_onset,
        )
