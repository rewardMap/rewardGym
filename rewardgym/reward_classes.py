from __future__ import annotations

import numpy as np

from .utils import check_random_state


class BaseReward:
    def __init__(self, reward, p=1, random_state=1234):
        if not isinstance(reward, (list, tuple, np.ndarray)):
            reward = [reward]

        if not isinstance(p, (list, tuple, np.ndarray)):
            p = [p]

        self.reward = reward
        self.p = p

        self.random_state = check_random_state(random_state)

    def _reward_function(self, **kwargs):
        reward = self.random_state.choice(self.reward, p=self.p)
        return reward

    def __call__(self, **kwargs):
        return self._reward_function(**kwargs)

    def reset(self):
        pass


class DriftingReward(BaseReward):
    def __init__(
        self,
        reward: list | int | None = None,
        p: float | None = None,
        borders: list | None = None,
        gauss_sd: float = 0.025,
        random_state: int = 1234,
    ):
        if borders is None:
            borders = [0.25, 0.75]
        if reward is None:
            reward = [1, 0]
        if not isinstance(reward, (list, tuple, np.ndarray)):
            reward = [reward]

        self.random_state = check_random_state(random_state)

        if p is None:
            p = self.random_state.uniform(*borders)

        self.p = p
        self.initial_p = p
        self.reward = reward
        self.gauss_sd = gauss_sd
        self.borders = borders

    def _reward_function(self, **kwargs):
        reward = self.random_state.choice(self.reward, p=[self.p, 1 - self.p])

        next_val = self.p + self.random_state.normal(0, self.gauss_sd)

        if next_val > self.borders[1]:
            next_val = 2 * self.borders[1] - next_val
        if next_val < self.borders[0]:
            next_val = 2 * self.borders[0] - next_val

        self.p = next_val

        return reward

    def reset(self):
        self.p = self.initial_p


class PseudoRandomReward(BaseReward):
    def __init__(self, reward_list: list, random_state=1234):
        self.reward_list = reward_list
        self.random_state = check_random_state(random_state)
        self._generate_sequence()

    def _reward_function(self, **kwargs):
        reward = self.rewards.pop()

        if len(self.rewards) == 0:
            self._generate_sequence()

        return reward

    def _generate_sequence(self):
        self.rewards = self.random_state.choice(
            self.reward_list, size=len(self.reward_list), replace=False
        ).tolist()

    def reset(self):
        self._generate_sequence()


class RewardRelation:
    def __init__(self, reward_nodes):
        self.reward_nodes = reward_nodes

    def apply(self, current_node=None, reward_locations=None):
        raise NotImplementedError


class UpdateOtherRewards(RewardRelation):
    def apply(self, current_node=None, reward_locations=None):
        if reward_locations is None:
            return

        if current_node in self.reward_nodes:
            for rw in self.reward_nodes:
                if rw != current_node:
                    reward_locations[rw]()
