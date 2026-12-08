from psylog import BaseLogger, CategoryConfig, LogMode
from psylog.interfaces import SystemClock
import time

from .protocols import ClockProtocol, LoggerProtocol


class TimeClock(SystemClock):
    """
    Simple Clock not really intended for use in experiments.
    But I does the trick for testing etc. Subtracts the time at creation, to
    get more useful seconds.
    """

    def reset(self):
        self.init_time = time.time()


class ExperimentLogger(BaseLogger, LoggerProtocol):
    """
    Logger class to log what is going on during the experiment.
    """

    def __init__(
        self,
        file_name: str | None,
        clock: ClockProtocol | None = None,
        participant_id: str | None = None,
        task: str | None = None,
        run: int | None = None,
        sep: str = "\t",
        na: str = "n/a",
        categories=None,
    ):
        """
        Logger class to help with logging during a potential fMRI experiment,
        which is implemented in PsychoPy.

        Parameters
        ----------
        file_name : str
            Name of the output file - if None writes to dictionary.
        global_clock : core.Clock
            Clock that is used by the experiment.
        participant_id : str
            The participant id (logged as its own persistent column)
        task : str, optional
            The task, also logged as persistent column, by default "hcp"
        run : int, optional
            The run, also logged as persistent column, by default 1
        sep : str, optional
            What kind of separator to use in output file, by default "\t"
        na : str, optional
            How NaN values are written to file, by default "n/a"
        """

        if categories is None:
            categories = get_rewardmap_defaults()

        static_columns = {
            k: v
            for k, v in zip(
                ["participant_id", "task", "run"], [participant_id, task, run]
            )
            if v is not None
        }
        # Initialize ParentLogger with base parameters
        super().__init__(
            file_name=file_name,
            sep=sep,
            na=na,
            categories=get_rewardmap_defaults(),
            static_columns=static_columns,
            clock=clock,
        )

    def update_trial_info(self, **kwargs):
        """Update trial-related state information."""
        self.set_trial_time()

        for k, v in kwargs.items():
            if (
                k in self.categories_dict
                and self.categories_dict[k].mode == LogMode.STATE
            ):
                self.categories_dict[k].set_state(v)

    def get_data_file(self):
        if self.file_name is None:
            return self._output.data
        else:
            return self.file_name


def get_rewardmap_defaults():
    categories = [
        CategoryConfig(
            name="onset",
            default="n/a",
            mode=LogMode.IMPLIED,
            description="Event onset time",
            units="seconds",
            data_type=(float),
        ),
        CategoryConfig(
            name="duration",
            default="n/a",
            mode=LogMode.IMPLIED,
            description="Event duration",
            units="seconds",
            data_type=(float),
        ),
        CategoryConfig(
            "trial_type",
            "n/a",
            mode=LogMode.STATE,
            description="Type of the trial, e.g., the condition in ",
            units="n/a",
        ),
        CategoryConfig(
            "event_type",
            default="n/a",
            mode=LogMode.EVENT,
            description="BIDS is a bit weird in this regard, so this is now the specific event in the trial.",
            units="n/a",
        ),
        CategoryConfig(
            "response_time",
            "n/a",
            mode=LogMode.EVENT,
            description="Time between stimulus and response",
            units="seconds",
            data_type=(float),
        ),
        CategoryConfig(
            "response_button",
            "n/a",
            mode=LogMode.EVENT,
            description="Button pressed in response",
            units="n/a",
        ),
        CategoryConfig(
            "response_late",
            "n/a",
            mode=LogMode.EVENT,
            description="Whether response was too late",
            units="n/a",
        ),
        CategoryConfig(
            "action",
            "n/a",
            mode=LogMode.EVENT,
            description="Action taken by participant",
            units="n/a",
        ),
        CategoryConfig(
            "reward",
            None,
            mode=LogMode.EVENT,
            description="Reward received",
            units="arbitrary unit",
            data_type=None,
        ),
        CategoryConfig(
            "trial",
            -1,
            mode=LogMode.STATE,
            description="Trial",
            units="arbitrary unit",
            data_type=(int),
        ),
        CategoryConfig(
            "current_location",
            "n/a",
            mode=LogMode.STATE,
            description="Current location in environment",
            units="n/a",
        ),
        CategoryConfig(
            "trial_time",
            "n/a",
            mode=LogMode.IMPLIED,
            description="Time since trial start",
            units="seconds",
            data_type=(float),
        ),
        CategoryConfig(
            "total_reward",
            "n/a",
            mode=LogMode.STATE,
            description="Cumulative reward received",
            units="arbitrary unit",
        ),
        CategoryConfig(
            "avail_actions",
            "n/a",
            mode=LogMode.STATE,
            description="Available actions at this point",
            units="n/a",
        ),
        CategoryConfig(
            "misc",
            "n/a",
            mode=LogMode.STATE,
            description="Miscellaneous information",
            units="n/a",
        ),
        CategoryConfig(
            "TR",
            0,
            mode=LogMode.STATE,
            description="MRI volume acquisition number",
            units="n/a",
            data_type=(int),
        ),
        CategoryConfig(
            "expected_duration",
            "n/a",
            mode=LogMode.EVENT,
            description="Expected duration of event",
            units="seconds",
            data_type=(float, int),
        ),
        CategoryConfig(
            "start_position",
            "n/a",
            mode=LogMode.STATE,
            description="Starting position for trial",
            units="n/a",
        ),
        CategoryConfig(
            "rl_label",
            "n/a",
            mode=LogMode.EVENT,
            description="Reinforcement learning label",
            units="n/a",
        ),
    ]

    return categories
