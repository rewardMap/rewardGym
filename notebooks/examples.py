# ---
# jupyter:
#   jupytext:
#     formats: ipynb,py:percent
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#       jupytext_version: 1.19.6
#   kernelspec:
#     display_name: Python 3 (ipykernel)
#     language: python
#     name: python3
# ---

# %%
# %reload_ext autoreload
# %autoreload 2
import matplotlib.pyplot as plt
import numpy as np

# %% [markdown]
# # The tutorial to rule them all

# %% [markdown]
# You are here to learn about `rewardgym` - so here is the complete guide.
#
# This guide will cover:
#
# * The graph - i.e. the core of the environment
# * adding rendering
# * action spaces
# * how to simplify your analysis (running)
# * adding agents
#
# This will be done using common tasks as examples.

# %% [markdown] jp-MarkdownHeadingCollapsed=true
# # The environment
#
# For `rewardgym` we borrow the term *environment* from the reinforcement learning community to describe a *task* or an *experiment*. We also set *trials* equivalent to *episodes*. Where a trial in `rewardgym` describes the individual steps or phases of a *trial*. At the end of an *episode*, we `reset` the environment and start again.
#
# The *environment* thus has to describe the structure of each *trial* in the experiment. The structure in classic reward learning experiments in psychology and neuroscience is often relatively simple, so we can abstract the experiment using a **graph**.
#
# In our setting, each node in the **graph** describes a specific phase in the trial, potentially containing multiple visual displays, and usually terminating with an **action**. The currently active node in the **graph** is also called the **agent**'s location. Where **agent** is losely defined as the entity (participant, animal, algorithm, model) doing the experiment. The edges in the graph, then describe, the transition to the next node in the graph caused by an **action**.
#
# ## Two-armed bandit task
# To make the implementation more concrete, we start with a two-armed bandit task as an example, which might look like this:
# Each trial starts with a short fixation period, after which two images appear. Then the participant (agent) presses the "left arrow" key to select either the image on the left of the screen or the "right arrow" key to select the image on the right. The selected image is highlighted, a short fixation period follows and then the reward is indicated on the screen.
#
# For `rewardgym` we migth abstract the task into three destinct steps.
#
# * Step 1: Fixation, stimulus presentation, selection and highlighting.
# * Step 2 (the participant pressed left): Delay and reward for the image on the left side of the screen.
# * Step 3 (the participant pressed right): Delay and reward for the image on the right side of the screen.
#
#
# This is represented in the graph below, which is a Python dictionary, where each key represents a node and the the value the list of possible next nodes that can be reached from that node.

# %%
bandit_graph = {0: [1, 2], 1: [], 2: []}

# %% [markdown]
# Here `0`, encompasses all the steps described in step 1, including how left and right button presses lead to the next steps, indicated by the list `[1, 2]`. Both steps `1` and `2` are **terminal**, this means they indicated the end of the trial (empty list). To introduce a bit more jargon, we refer to each *step* as the *state* of the environment. Furthermore, the environment's *state*, will also be returned as an **observation**. Note, that there is no definition of the actual **action** in the graph, instead, `rewardgym` assumes that an action is an integer index into the transition list[^1].
#
#
#
# [^1]: Integers for both action spaces and observations can simplify computational models, in that the entire state action space is captured by a n_states x n_actions matrix. The tasks `rewardgym` aims at are usually not so complex, that they are prohibitive of tabular reinforcement learning algorithms.

# %% [markdown]
# To finalize the task definition, we will also need to add rewards. In our example the left image is associated with a 50 % reward of 1, and 0 otherwise and the right with a reward of 1 75 % of the time and 0 otherwise. `rewardgym` uses a separate dictionary for this, which associates locations with reward classes:

# %%
from rewardgym.reward_classes import BaseReward

bandit_rewards = {
    1: BaseReward([1, 0], p=[0.5, 0.5], random_state=2026),
    2: BaseReward([1, 0], p=[0.8, 0.2], random_state=2026),
}

# %% [markdown]
# There are other reward classes as well, which will be described elsewhere. After defining a reward class, the instance can be called to sample a reward:

# %%
# Running samples of the 50 - 50 reward distribution
n_samples = 100
reward_example = bandit_rewards[1]  # Using one of the reward classes from the bandit
fig, ax = plt.subplots(figsize=(5, 2))
ax.hist([reward_example() for _ in range(n_samples)], bins=[-0.5, 0.5, 1.5], rwidth=0.2)
ax.set(
    title=f"reward distribution ({n_samples} samples)",
    ylabel="counts",
    xlabel="reward",
    xticks=[0.0, 1.0],
)

# %% [markdown]
# Defining the graph and rewards is enough to describe the basic environment.

# %%
from rewardgym.environments import BaseEnv

bandit_environment = BaseEnv(
    environment_graph=bandit_graph, reward_locations=bandit_rewards, random_state=555
)

# %% [markdown]
# The graph that is being used can be visualized using the `plot_env_graph` utility. And we can also print the actual graph representation that is being used by `rewardgym`.
#
# The full graph representation, uses a dictionary for each node (not a list) and explicitly specifies the transitions of each action - printed below:

# %%
from rewardgym.environments.visualizations import plot_env_graph

fig, axes = plt.subplots(1, 1, figsize=(5, 2))
plot_env_graph(bandit_environment, ax=axes)
print(bandit_environment.full_graph)

# %% [markdown]
# This basic environment can be used to set up the classic training loop, which is commonly used for reinforcement learning experiments.

# %%
n_episodes = 10  # The number of trials

for e in range(n_episodes):
    done = False
    obs = bandit_environment.reset()  # At the start of each episode or trial, the environment is reset (location=0) and the observation is
    # being returned.
    while not done:
        action = bandit_environment.action_space.sample()  # This samples from the action space of 2, one of the few remants of gymnasium...
        obs_next, reward, terminated, truncated, info = bandit_environment.step(
            action
        )  # The next observation and other information are
        # being obtained
        done = terminated or truncated  # Check if the trial has ended.

# %% [markdown]
# The environment comes with tracking utilities, which start a new step at each `env.reset` and finalizes it during `env.step`. If `env.step` is not terminal, a new step is appended.

# %%
print(bandit_environment.tracker.steps[0])
# Retrieve a dictionary of all the fields data:
bandit_data = bandit_environment.tracker.get_data()

fig, axes = plt.subplots(1, 1, figsize=(5, 2))
axes.plot(bandit_data["reward"], "--")
axes.scatter(np.arange(n_episodes), bandit_data["reward"], c=bandit_data["action"])
axes.set(title="bandit env: rewards", ylabel="reward and actions", xlabel="trial")

# %% [markdown]
# ## Classical Conditioning
#
# Classical conditioning are common in psychology and cognitive neuroscience, but they can be tricky for a framework like this, because there is no separation between actions and state transitions.
#
# In `rewardgym` we would work around this, but using a probabilistic initial node and assuming that there's only a dummy action of `0` for the step.
#
# An example could be a two stimulus classical conditioning experiment, where the CS+ is a partial reinforcer and the second stimulus is the CS-.

# %%
cc_graph = {0: {0: ([1, 2], 0.5)}, 1: [], 2: []}

cc_rewards = {
    1: BaseReward([1, 0], p=[0.75, 0.25], random_state=2026),
    2: BaseReward([0], p=[1.0], random_state=2026),
}

cc_environment = BaseEnv(environment_graph=cc_graph, reward_locations=cc_rewards)

fig, axes = plt.subplots(1, 1, figsize=(5, 2))
plot_env_graph(cc_environment, ax=axes)
print(cc_environment.full_graph)

# %%
n_episodes = 10  # The number of trials

for e in range(n_episodes):
    done = False
    obs = cc_environment.reset()  # At the start of each episode or trial, the environment is reset (location=0) and the observation is
    # being returned.
    while not done:
        action = cc_environment.action_space.sample()  # This samples from the action space of 1, one of the few remants of gymnasium...
        obs_next, reward, terminated, truncated, info = cc_environment.step(
            action
        )  # The next observation and other information are
        # being obtained
        done = terminated or truncated  # Check if the trial has ended.

# %%
print(cc_environment.tracker.steps[0])
# Retrieve a dictionary of all the fields data:
bandit_data = cc_environment.tracker.get_data()

fig, axes = plt.subplots(1, 1, figsize=(5, 2))
axes.plot(bandit_data["reward"], "--")
axes.scatter(np.arange(n_episodes), bandit_data["reward"], c=bandit_data["next_obs"])
axes.set(title="bandit env: rewards", ylabel="reward and next_obs", xlabel="trial")

# %% [markdown]
# Probabilistic transitions can also be tied to multiple actions. For example in the classic two-step task, the graph would look like this:
#
# ```python
# graph = {
#     0: ([1, 2], 0.7), # Note that we do not even need to define an action here.
#     1: [3, 4],
#     2: [5, 6],
#     3: [],
#     4: [],
#     5: [],
#     6: [],
# }
# ```
# To illustrate what the probability means, here is the unpacked graph:
# ```python
# graph = {
#     0: {0: ([1, 2], 0.7), 1: ([2, 1], 0.7)},
#     1: {0: 3, 1: 4},
#     2: {0: 5, 1: 6},
#     3: [],
#     4: [],
#     5: [],
#     6: [],
# }
# ```
# The probability determines how likely the agent is to end up in the target state, which is the first state in the list that is being associated with the action. Here, this would mean: If the agent chooses `0`, they would end up with 70 % probability in state 1 and in state 2 in the rest of the cases. If there are more states, e.g. ``0: ([1, 2, 3], 0.7)``, state 1 would still be selected with 70 % probability, and in the remaining 30 % states 2 or 3 would be sampled with equal probability.
#
# This is utilized in another sceneario, by introducing `skip` nodes at the beginning of the episode. This can be useful, if the environment should be able to sample from different conditions. I use this for example in the go-nogo task:
#
# ```python
# graph = {0: {0: ([1, 2, 3, 4], 0.25), "skip": True},
#   1: [7, 8],
#   2: [5, 6],
#   3: [8, 7],
#   4: [6, 5],
#   5: [],
#   6: [],
#   7: [],
#   8: [],
#         }
# ```
#
# Here `env.reset` will return the second state, e.g. `2` and the environment mocks a `0` action. I.e. the first step is executed, but only the step's info and observation will be returned and replace the normal `env.reset` observation.

# %% [markdown]
# ## Graph Summary
#
# In summary the graph has a few common node configurations:
#
# 1. ``0: [1]`` and `0: {0 : 1}` - a forced transition. Action `0` always leads to state `1`
# 2. ``0: []`` - a terminal node, the episode or the trial ends here
# 3. ``0: [1, 2]`` or ``0: {0: 1, 1: 2}`` - a deterministic decision node: Action `0` alwys leads to state `1` and action `1` leads to state `2`
# 4. ``0: ([1, 2], 0.7)`` or ``0: {0: ([1, 2], 0.7), 1: ([2, 1], 0.7)}`` - a probabilistic decision node. Action `1` only leads to state `2` in 0.7 % of the cases.
# 5. ``0: {0: ([1, 2, 3, 4], 0.25), skip: True}`` - a skip node, action `0` is mocked, and one of the follow up states is sampled

# %% [markdown]
# ## Building your own task
#
# There are two common task examples already here in the documentation and I would advices to look at the other tasks that have already been implemented in the toolbox.
#
# But as a general advice:
#
# 1. Be clear what you want to model - what are the observation states that will be important later in the analyses and what are the observation states that make sense when setting up the environment. I recommend reading the next section, which provides a bit more intuition on how the experiment could look like.
# 2. When and where should rewards happen. Do you want to model costs, should rewards only happen at the end of the trial, do you want to model transitions as rewards?
# 3. What are the transitions between states, and how do a participant's action contribute to them?
#
# And in practice:
#
# 1. Define a graph describing trial structure(s) - if there are different trials that should be in a single graph.
# 2. Define terminal states by using empty lists.
# 3. Add rewards to nodes in the graph.
# 4. Create the environment, the `BaseEnv` only needs the graph and reward locations.
# 5. Do a simulation run using `reset` and `step`, to see if the general logic pans out. Use the `tracker` to investigate the different.

# %% [markdown]
# # Adding Rendering

# %% [markdown]
# The previous section described how to use a graph to describe experiments. Given the plethora of RL frameworks, `rewardgym` should probably not be the toolbox of choice, if experimentations with RL agents is the goal.
#
# `rewardgym` has a different focus - using the RL language to collect data to model experiment, do simulations and collect data from real participants. And a key feature for this is being able to describe the experiment in more detail, for example by providing rendering information.
#
# The most important feature since the `1.0.0`release of `rewardgym` is that rendering is backend indepedent. Early versions needed to implement e.g. PsychoPy and Pygame render information separately and had to make sure that simulation code actually matches the rendering code. This is not necessary anymore. A single task definition allows the swapping of presentation, simulation, and input modes seamlessly.

# %% [markdown]
# ## The core idea
#
# In `rewardgym` we utilize directed graphs, which were introduced in the previous section. These graphs describe how an agent moves through a given trial in an experiment. Observations or states have only very abstract meanings, e.g. state `0` in the bandit example means there are two options, the agents chooses one. Rendering is putting some color in the abstraction.
#
# ### Routines
# For rendering, we add a list to each node in the graph, that describes the order of presentations which typically ends in action collection.
#
# In `rewardgym` this means, we add one or more `Routine`s to a node in the environment. `Routines` are complete presentation workflows, they draw a stimulus, they render it, provide logging and `ResponseRoutines` collect data, whereas `PresentationRoutines` only present stimuli.
#
# Almost all `Routines` rely on two base classes. For presentation `Routines` it is the `DynamicRoutine` for `ResponseRoutines` it is the `ActionRoutine`.

# %% [markdown]
# `DynamicRoutines` are used for presentations of stimuli, where the `FeedbackRoutine` and `PresentationRoutine` are the most used subclasses. The `DynamicRoutine` has the following steps:
#
# `callback` -> `draw` -> `flip` -> `wait` -> `log` -> `callback`
#
# Callbacks will be later described in detail (together with *contexts*), but are function usually used to modify stimulus presentation (select or unselect stimuli, move positions, etc.) or add additional logging information. Draw adds the stimuli to be presented to the backend specific draw order. Flip puts the stimuli on the screen (if the backend flip does not provide information, the `clocks` time after the call will be used to define the stimulus onset. Then the wait period starts, currently this is done by continuely polling the clock - meaning durations won't be a 100 % accurate for PsychoPy or Pygame, where frame-counting is recommended. After the wait-time the event is logged and anoter callback can be introduced.
#
# The `PresentationRoutine` is an implementation without callbacks, for a straightforward presentation of stimuli.
#
# `draw` -> `flip` -> `wait` -> `log`

# %% [markdown]
# `ActionRoutine`s do a bit more:
#
# `callback` -> `check if responses were given too-early` -> `draw` -> `flip` -> `log` -> `response-handling`  -> `callback` -> `draw` -> `flip` -> `wait` -> `log`
#
# The workflow is: Draw stimuli on the screen and open the response window immediately. Optionally check if there are any fitting responses in the keyboard buffer, if yes, open up the `too-early` branch after `response collection`. Start the response window and record responses accordingly. Optionally have a second stimulus presentation phase. Again callbacks can be used to change stimulus states.
#
# For example, the `NAFCRoutine` (n-alternative-forced-choice routine), can randomize stimulus locations on the screen (using callbacks), record participant actions and afterward highlight the selected stimulus. A bit simple is the `ChangeSceneAfterAction` routine, which can be used to define a second stage just after stimulus presentation.

# %% [markdown]
# ### Stimulus definitions
#
# To tell the routines what to put on the screen, `StimulusDefinitions` are necessary. These follow largely the arguments of `psychopy.visual` objects. As an example: the `ImageDefinition` has properties like `image`, `size`, `opacity` `pos`. The only exception is the `autoDraw` property - it works just as in PsychoPy, but can be defined at definition time, rather than begin set after creation.
#

# %% [markdown]
# ### Contexts
#
# A short introduction to contexts. `StepContext` and `EnvironmentContext` are two dataclasses that are utilized by the environment and the routines. The `EnvironmentContext` contains all the information of the backend: How to put stimuli on the screen, how to track the time, response collection, logging and more. `StepContext`s have access to the `EnvironmentContext` and information about the current `step` of the environment, like the reward received, current or previous actions, and more.
#
# There will be more details in a later section, however, contexts play an important role, for both rendering workflows and the routine's callbacks. For now, they are used to add some "color" to the description above.

# %%
# A simple presentation routine:
from rewardgym.render.routines import PresentationRoutine
from rewardgym.render.stimulus_definitions import TextDefinition
from rewardgym.environments.visualizations import preview_routine

hello_world_text = TextDefinition(
    name="text",  # Each definition in a routine needs a unique name
    text="Hello World!",
    height=150,
)

hello_world_routine = PresentationRoutine(
    duration=1.0,
    rl_label="obs",  # rl_labels can be used to simplify read outs of logfiles.
    stimulus_definitions=[hello_world_text],
    name="hello_world",  # names are logged as the event's 'event_type'
    flip=True,  # Flips can be suppressed, but usually are performed
    poll_keys=True,  # During 'wait' periods, the keyboard buffer is continously emptied and responses are recorded, this can be suppressed.
)

step = preview_routine(
    hello_world_routine, mode="pygame-headless"
)  # rewardgym has a utility to preview routines.
# I strongly recommend not to use psychopy or pygame as modes in the preview_routine function, windows are not automatically closed after wa
# The step here is the same, as recorded by the environment.tracker object.

# When using `pygame-headless`, the image is stored in the events:
fig, ax = plt.subplots(1, 1)
ax.imshow(step.events[-1].frame)
ax.axis("off")

# %%

# %%

# %%
