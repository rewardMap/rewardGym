from difflib import get_close_matches
from .protocols import PluginProtocol


class UnknownTaskError(ValueError):
    pass


class UnknownBackendError(ValueError):
    pass


class UnknownStimulusError(ValueError):
    pass


class ClockMismatchError(ValueError):
    pass


class RequiredSettingError(ValueError):
    pass


error_registry = {
    "backend": UnknownBackendError,
    "task": UnknownTaskError,
}


def available_backends():
    from .render.backends import BACKENDS

    return list(BACKENDS.keys())


def available_tasks():
    from . import _task_registry

    return list(_task_registry.keys())


def get_available(kind: str):
    if kind == "backend":
        return available_backends()

    if kind == "task":
        return available_tasks()

    raise ValueError(f"{kind} is not implemented as availability")


def suggest_matches(input_arg, available, n=3):
    return get_close_matches(input_arg, available, n=n)


def check_availability(input_arg, kind, fail=True):
    available = get_available(kind)

    if input_arg in available:
        return True

    if fail:
        suggestions = suggest_matches(input_arg, available)

        hint = ""

        if suggestions:
            suggestion_text = ", ".join(repr(i) for i in suggestions)
            hint = f"\nDid you mean: {suggestion_text}?"

        raise error_registry[kind](
            f"{input_arg} is not a registered {kind}.{hint}\nRegistered as {kind} are: {available}"
        )

    return False


def validate_plugin_settings(
    plugin: PluginProtocol, settings: dict | None, strict: bool = False
):
    required_settings = plugin.required_settings

    if required_settings is None:
        return True

    elif settings is None:
        if strict:
            raise RequiredSettingError(
                f"Settings are 'None', but Plugin {type(plugin).__name__} requires {required_settings}."
            )

        return False
    else:
        missing = [key for key in required_settings if key not in settings]

        if missing:
            if strict:
                raise RequiredSettingError(
                    f"Plugin {type(plugin).__name__} is missing {missing} from settings."
                )
            else:
                return False
        else:
            return True


def check_list_type(check_list: list):
    if not check_list:
        return None  # Handle empty list
    first_type = type(check_list[0])
    return first_type if all(type(item) is first_type for item in check_list) else None
