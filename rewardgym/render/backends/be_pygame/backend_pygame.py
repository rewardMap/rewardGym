import time
from collections import deque

import numpy as np
import pygame

from ....logging import ExperimentLogger
from ....protocols import DisplayProtocol
from ...events import wait
from ...input_handling import BaseInputHandler
from ..backend_base import EnvironmentContext, FlipValue, RewardGymBackend
from ..be_simulation.backend_simulation import SimulationInput
from .factory_pygame import PygameFactory


class PygameBackend(RewardGymBackend):
    mode = "pygame"

    def setup(self, context: EnvironmentContext):
        if context.clock is None:
            from ....logging import TimeClock

            context.clock = TimeClock()

        if context.window is None:
            context.window = PygameWindow()

        if context.input_handler is None:
            context.input_handler = PygameInput(win=context.window)

        if context.logger is None:
            context.logger = ExperimentLogger(file_name=None, clock=context.clock)

        if context.render is None:
            context.render = PygameDisplay(context.window)

        context.stimuli = PygameFactory()


class PygameBackendHeadless(RewardGymBackend):
    mode = "pygame-headless"

    def setup(self, context: EnvironmentContext):
        if context.clock is None:
            from ....stubs import Clock

            context.clock = Clock()

        if context.window is None:
            context.window = PygameWindow(capture_frames=True)

        if context.logger is None:
            context.logger = ExperimentLogger(file_name=None, clock=context.clock)
            context.logger.create()

        if context.input_handler is None:
            context.input_handler = SimulationInput(clock=context.clock)

        if context.render is None:
            context.render = PygameDisplayHeadless(context.window)

        context.stimuli = PygameFactory()


class PygameDisplay(DisplayProtocol):
    def __init__(self, window, **kwargs):
        self.win = window

    def flip(self) -> FlipValue:
        frame = self.win.flip()
        return FlipValue(frame=frame)

    def schedule_on_flip(
        self,
        callback,
        *args,
        **kwargs,
    ):
        self.win.callOnFlip(
            callback,
            *args,
            **kwargs,
        )

    def wait(self, *args, **kwargs):
        return wait(
            *args,
            **kwargs,
        )


class PygameDisplayHeadless(PygameDisplay):
    def wait(self, **kwargs):
        return wait(**kwargs)


class PygameWindow:
    def __init__(
        self,
        size=(1200, 800),
        color=(128, 128, 128),
        caption="Experiment",
        capture_frames=False,
    ):
        pygame.init()
        pygame.font.init()

        self.width = size[0]
        self.height = size[1]

        self.background_color = color

        self.screen = pygame.display.set_mode(size)

        pygame.display.set_caption(caption)

        self._draw_queue = []
        self._auto_draw = []
        self._flip_callbacks = deque()
        self.capture_frames = capture_frames

    def register_draw(self, stim):
        self._draw_queue.append(stim)

    def register_auto_draw(self, stim):
        self._auto_draw.append(stim)

    def unregister_auto_draw(self, stim):
        try:
            self._auto_draw.remove(stim)
        except ValueError:
            pass

    def callOnFlip(self, callback, *args, **kwargs):
        self._flip_callbacks.append((callback, args, kwargs))

    def flip(self):
        self.screen.fill(self.background_color)

        for stim in self._auto_draw:
            stim._render()

        for stim in self._draw_queue:
            stim._render()

        self._draw_queue.clear()

        image = None

        if self.capture_frames:
            image = pygame.surfarray.array3d(self.screen)
            image = np.transpose(image, (1, 0, 2))

        pygame.display.flip()

        while self._flip_callbacks:
            callback, args, kwargs = self._flip_callbacks.popleft()
            callback(*args, **kwargs)

        return image

    def close(self):
        pygame.display.quit()
        pygame.quit()

    def psychopy_to_pygame(self, pos):
        x = self.width / 2 + pos[0]
        y = self.height / 2 - pos[1]

        return x, y


class PygameInput(BaseInputHandler):
    def __init__(self, win=None, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.start_time = time.perf_counter()
        self.win = win

    def get_keys(self):
        out = []

        now = time.perf_counter() - self.start_time

        for event in pygame.event.get():
            if event.type == pygame.KEYDOWN:
                out.append(
                    (
                        pygame.key.name(event.key),
                        now,
                    )
                )

            elif event.type == pygame.QUIT:
                out.append(
                    (
                        self.kill_switch,
                        now,
                    )
                )

        return out

    def _close(self):
        if self.win is not None:
            self.win.close()
        else:
            pygame.quit()

        raise ExperimentQuit()


class ExperimentQuit(Exception):
    pass
