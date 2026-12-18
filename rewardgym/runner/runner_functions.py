from dataclasses import dataclass
import warnings
from ..validation import check_list_type
from ..environments import RenderEnv


@dataclass(kw_only=True)
class RunnerContext:
    episode: int = 0
    settings: dict | None = None
    n_episodes: int = 0
    actions: list | None = None

    def __post_init__(self):
        if self.settings is None:
            self.settings = {}

        if self.actions is None:
            self.actions = []

        self.conditions = self.settings.get("condition", None)
        self.condition_dict = self.settings.get("condition_dict", None)
        self.validate_conditions()
        self.add_remainder = self.settings.get("add_remainder", False)

    def validate_conditions(self):
        if (self.conditions is not None) and len(self.conditions) < self.n_episodes:
            raise ValueError("Less conditions than maximum number of episodes!")

        if self.conditions is not None:
            list_type = check_list_type(self.conditions)
            if list_type is None:
                raise ValueError("Conditions need to be of the same type!")
            if isinstance(list_type, dict) and self.condition_dict is not None:
                warnings.warn(
                    "Provided a list of dictionary conditions and a condition_dict. Ignoring condiction_dict"
                )
            elif isinstance(list_type, str):
                if self.condition_dict is not None:
                    missing = [
                        con
                        for con in set(self.conditions)
                        if con not in self.condition_dict
                    ]

                    if missing:
                        raise ValueError(
                            f"Condition {missing} not in condition_dict. All conditions need to be present in the dictionary."
                        )
                else:
                    raise ValueError(
                        "When using string conditions, a condition_dict need to be defined!"
                    )
        else:
            return

    @property
    def current_condition_name(self):
        if self.conditions is None:
            return None
        else:
            return self.conditions[self.episode]

    @property
    def current_condition(self):
        if isinstance(self.current_condition_name, dict):
            return self.current_condition_name
        elif self.condition_dict is None or self.current_condition_name is None:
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


def update_trials(settings: dict, env: RenderEnv, episode: int):
    # Update timings
    if settings["update"] is not None and len(settings["update"]) > 0:
        for k in settings["update"]:
            for jj in env.info_dict:
                if "render" in env.info_dict[jj]:
                    for ii in env.info_dict[jj]["render"]:
                        if ii.name == k:
                            ii.duration = settings[k][episode]
