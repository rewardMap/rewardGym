# ---
# jupyter:
#   jupytext:
#     formats: ipynb,py:percent,md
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
# # TODOS
#
# - [ ] AutoAction needs to properly track
# - [ ] NAFC needs to terminate if no actions has been presented - probably via callbacks or presentation status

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

# %% [markdown]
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
cc_data = cc_environment.tracker.get_data()

fig, axes = plt.subplots(1, 1, figsize=(5, 2))
axes.plot(cc_data["reward"], "--")
axes.scatter(np.arange(n_episodes), cc_data["reward"], c=cc_data["next_obs"])
axes.set(
    title="conditioning env: rewards", ylabel="reward and next_obs", xlabel="trial"
)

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
# The most important feature since the `1.0.0`release of `rewardgym` is that rendering is backend indepedent. Early versions needed to implement PsychoPy and Pygame rendering separately and had to make sure that simulation code actually matches the rendering code. This is not necessary anymore. A single task definition allows the swapping of presentation, simulation, and input modes seamlessly.

# %% [markdown]
# ## The core idea
#
# In `rewardgym` we utilize directed graphs, which were introduced in the previous section. These graphs describe how an agent moves through a given trial in an experiment. Observations or states have only very abstract meanings, e.g. state `0` in the bandit example means there are two options, the agents chooses one. Rendering is putting some color on the abstraction.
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

# When using `pygame-headless`, the image is stored in the Events dataclass:
fig, ax = plt.subplots(1, 1)
ax.imshow(step.events[-1].frame)
ax.axis("off")

# %% [markdown]
# ## Finessing the Bandit Task
#
# With these tools in hand it is possible to bring the bandit task to life.
#
# The bandit task uses the structure below:

# %%
from rewardgym.reward_classes import BaseReward

bandit_graph = {0: [1, 2], 1: [], 2: []}

bandit_rewards = {
    1: BaseReward([1, 0], p=[0.5, 0.5], random_state=2026),
    2: BaseReward([1, 0], p=[0.8, 0.2], random_state=2026),
}

# %% [markdown]
# The first note is a decision between two different branches in the graph, the two bandits - i.e. two different stimuli. The decision leads to a terminal node, where the reward will be provided.
#
# In a more classical psychological experiment, this could mean: The experiment starts with a fixation cross, then two stimuli are presented on the left and right side of the screen, the participant presses a button, highlighting one of the stimuli, and finally the reward is displayed on the screen.
#
# `rewardgym` has a small gallery of available stimuli, so we rely on these for convenience, we will use robots from the gonogno task as "bandits". But any path to an image or an image array will do.
#
# Below will be a worked example on how to setup the experiment. We will use the `NAFCRoutine` for action collection in the first step. This routine was designed for N-alternative forced choice situations, such as this here and includes response highlighting after response collection. We will also use the `FeedBackRoutine` which as a few useful callbacks for reward presentations.

# %%
from rewardgym.render.stimuli import robot_images  # getting the Robot images
from rewardgym.render.stimulus_definitions import (
    ImageDefinition,
)  # We already have access to TextDefinitions
from rewardgym.render.routines import (
    NAFCRoutine,
    FeedBackRoutine,
)  # The presentation routine is also already loaded.

# First we set up the individual elements, they could also be defined in the routines directly:
fixation = TextDefinition(
    text="+",
    name="fixation",
    height=90,
    autoDraw=True,  # Using autodraw here, because we want the fixation cross on the screen at all times.
)

stimulus1 = ImageDefinition(
    image=robot_images.draw_robot(body_color="blue", second_color="blue"),
    name="stim1",
    pos=(-300, 0),  # Left side of the screen, but not really needed due to NAFCRoutine.
)

stimulus2 = ImageDefinition(
    image=robot_images.draw_robot(body_color="orange", second_color="orange"),
    name="stim2",
    pos=(300, 0),
)

reward = TextDefinition(text=": )", name="win", height=100, ori=90, pos=(0, 125))
noreward = TextDefinition(text=": |", name="lose", height=100, ori=90, pos=(0, 125))

response_collection = NAFCRoutine(
    name="response",  # would recomment 'response' for response collection routines.
    key_dict={
        "left": 0,
        "right": 1,
    },  # Mapping of buttons, many to one mapping is possible.
    stimulus_mapping={0: stimulus1, 1: stimulus2},  # Mapping buttons to stimuli
    scene_stimuli=[],  # If there would be other stimuli on the screen, that are not selectable stimuli.
    rl_label="action",  # The logger uses 'rl_labels' to simplify analysis later.
    presentation_settings={  # These are setting for action routines.
        "rl_label_before": "obs",
        "duration_after": 1.0,  # The duration of the feedback
    },  # Stimulus presentation is the initial 'observation'
    positions={0: (-300, 0), 1: (300, 0)},
    duration=3.0,  # Three second duration
)  # Otherwise we use the routine's defaults

feedback = FeedBackRoutine(
    show_bar=False,
    feedback_stim={
        "win": reward,
        "zero": noreward,
    },  # Stimuli can be assigned to specific reward outcomes.
    rl_label="reward",
    show_feedbackstim=True,
    name="reward",
    duration=1.0,
    reward_text_template="",  # To not overload on switches: simply set the reward_text_templat to "" empty, to supress rendering.
)

# Now we can put it all into a dictionary of dictionary. What we are doing here is to augment each state of the original graph, with "render" information.
bandit_render = {
    0: {
        "render": [
            PresentationRoutine(
                stimulus_definitions=[fixation], name="fixation", duration=0.5
            ),
            response_collection,
        ]
    },
    1: {"render": [feedback]},
    2: {"render": [feedback]},
}


# %%
from rewardgym.environments import RenderEnv

bandit_env = RenderEnv(
    environment_graph=bandit_graph,
    reward_locations=bandit_rewards,
    name="bandit",
    n_actions=2,
    render_backend="pygame-headless",
    info_dict=bandit_render,
)

# %% [markdown]
# The `bandit_env` we created needs one more step, before it can be actually used - it needs to be `setup`. During `setup` the context based on the `render_backend` is created. If you want to use a different `Window` (highly recommended), for example when using PsychoPy, this would be the place for it.
#
# *Note: While `pygame` and `simulation` use their own backend implementations for `Window`, when using PsychoPy, you can provide a PsychoPy `Window` object*.
#
# The `setup` call also prepares the stimulus objects from `StimulusDefinitions`. For example in PsychoPy, a `TextDefinition` is used as the input to create a `psychopy.visual.TextStim` object. Again, `simulation` and `pygame` backends use `rewardgym` specific implementations that mirror `PsychoPy`, so we can use `psychopy.visual` stimuli without adding any compatibility layer.

# %%
bandit_env.setup(
    force_setup=True
)  # You might now see the pygame window pop up in your task-bar.
# Im necessary clean up:
bandit_env.tracker.reset()
bandit_env.context.clock.reset()

# %% [markdown]
# With these steps in place, we can now step through the environment one by one. For a first test, we do so without the loop.

# %%
obs, info = bandit_env.reset()

# Because we are in a simulation mode, we need explictly need the environment to inject an action and then collect it:
bandit_env.simulate_response(
    action=1,  # select stimulus 1
    rt=0.5,
)  # reaction time in seconds
bandit_env.get_pending_action()  # Consume the simulated action.

obs_next, reward, terminated, truncated, info = bandit_env.step(
    bandit_env.action
)  # action is stored in the environment

# You will need to execute the setup cell above to run again
bandit_env.close()

# %% [markdown]
# Let's visualize what has happened. We can do this by looping through the collected frames that are stored in the tracker.

# %%
n_events = sum([len(i.events) for i in bandit_env.tracker.steps])
fig, axes = plt.subplots(1, n_events, figsize=(15, 5))
axes = axes.flatten()

c = 0
for st in bandit_env.tracker.steps:
    for ev in st.events:
        if ev.frame is not None:
            axes[c].imshow(ev.frame)
            axes[c].axis("off")
            axes[c].set(
                title=f"Duration: {ev.duration}, Name: {ev.name}, RT: {ev.reaction_time}",
            )
        c += 1

plt.tight_layout()

# %% [markdown]
# If you are running larger experiments, it might be worth to collect non-frame information and reset the env.tracker each episode.

# %% [markdown]
# ## Logging
#
# The creation of the context automatically also creates an `rewardgym.logging.ExperimentLogger` instance. This is a `rewardgym` specialized wrapper around [psylog](https://github.com/SRSteinkamp/psylog), which I would recommend using at this time: Logging will fail if columns in the logger are not present.
#
# Also be aware that you need to call `ExperimentLogger.create()` once a logger instace has been created. When writing to file, there will be an error otherwise. But due to a bug in `psylog`, `file_name=None`, i.e. writing to a dictionary won't do anything without error or warning. Simulation modes will call the `create` method during setup, if no other logger is being provided.
#
# This means `rewardgym` also logs data in a BIDS compatible format in the background. By default it is saving to a dictionary in memory. But it is also possible to provide a logger instance, with a filename. In this case each event is written to the specified `.tsv` file.

# %%
# Logged data can be accessed like this:
import pandas as pd

pd.DataFrame(bandit_env.context.logger.get_data_file())

# %% [markdown]
# **Note:** For legacy reasons `rewardgym` still uses "event_type" for what in BIDS should be "trial_type". Whereas "trial_type" in general will encode conditions of the current trial.
#
# Additionally, the "trial" column won't be automatically updated.

# %% [markdown]
# ## Collecting data
#
# If you want to try out the experiment, set `if False` to `if True`. The loop below also showcases, how stimulus classes can be access directly from the environment context and how flip and draw commands are being used to display those. Here for example to wait for a response to start and to provide feedback if the response was too slow.
#
# You can press `q` to quit the experiment.
#
# Switching backends from pygame (e.g. for some piloting) to PsychoPy is pretty much trivial, as none of the backends are directly used.

# %%
from rewardgym.logging import ExperimentLogger, TimeClock

if False:
    n_episodes = 4  # The number of trials
    # Because it is not a simulation backend, we need to create the logger. To make sure the logger and the environment context use the same clock,
    # we will also need to define the clock here.
    clock = TimeClock()
    logger = ExperimentLogger(
        file_name=None, participant_id="test", task="bandit", run=1, clock=clock
    )
    logger.create()  # don't forget

    bandit_env = RenderEnv(
        environment_graph=bandit_graph,
        reward_locations=bandit_rewards,
        name="bandit",
        n_actions=2,
        render_backend="pygame",
        info_dict=bandit_render,
    )

    bandit_env.setup(
        logger=logger, force_setup=True, clock=clock
    )  # You might now see the pygame window pop up in your task-bar.
    # If necessary clean up:
    bandit_env.tracker.reset()

    # We can also use the contexts to add a bit more human interaction - e.g. by directly having access to the stimulus classes:
    are_you_ready = bandit_env.context.stimuli["text"](
        win=bandit_env.context.win,
        text="Are you ready? Press a key!",
        height=60,
        pos=(0, 100),
    )
    too_slow = bandit_env.context.stimuli["text"](
        win=bandit_env.context.win,
        text="Too slow!",
        name="slow",
        height=60,
        pos=(0, 100),
    )

    are_you_ready.draw()
    bandit_env.context.window.flip()
    pressed = []
    while not pressed:
        pressed = bandit_env.context.input_handler.get_keys()

    bandit_env.context.clock.reset()

    for e in range(n_episodes):
        done = False
        obs = bandit_env.reset()  # At the start of each episode or trial, the environment is reset (location=0) and the observation is
        # being returned.
        while not done:
            action, rt = bandit_env.get_pending_action()  # Consume the action.
            obs_next, reward, terminated, truncated, info = bandit_env.step(action)

            done = (
                terminated or truncated or action is None
            )  # Check if the trial has ended.

            if action is None:
                too_slow.draw()
                bandit_env.context.window.flip()
                bandit_env.context.render.wait(
                    bandit_env.context, time=1.0, poll_keys=False
                )

    bandit_env.close()

    pd.DataFrame(bandit_env.context.logger.get_data_file()).head(5)

# %% [markdown]
# ## Refining the experiment: Classical conditioning

# %% [markdown]
# This next section is about asserting fine-grained control over the task environment. Something that is not often done in Reinforcement Learning experiment, but more important for psychological or cognitive neuroscience research.
#
# We start with the graph and reward structure of the previous section:

# %%
cc_graph = {0: {0: ([1, 2], 0.5)}, 1: [], 2: []}

cc_rewards = {
    1: BaseReward([1, 0], p=[0.75, 0.25], random_state=2026),
    2: BaseReward([0], p=[1.0], random_state=2026),
}


# %% [markdown]
# And then add a stimulus information, using predefine stimuli from `rewardgym`.

# %%
from rewardgym.render.stimuli import mid_stimuli  # getting the Robot images
from rewardgym.render.stimulus_definitions import (
    ImageDefinition,
)  # We already have access to TextDefinitions
from rewardgym.render.routines import (
    AutoAction,
    FeedBackRoutine,
)  # The presentation routine is also already loaded.

# First we set up the individual elements, they could also be defined in the routines directly.
fixation = TextDefinition(
    text="+",
    name="isi",
    height=90,
    autoDraw=True,  # Using autodraw here, because we want the fixation cross on the screen at all times.
)

stimulus1 = ImageDefinition(
    image=mid_stimuli(amount="", shape="circle", other_color="blue"),
    name="stim1",
    pos=(0, 0),
)

stimulus2 = ImageDefinition(
    image=mid_stimuli(amount="", shape="diamond", other_color="orange"),
    name="stim2",
    pos=(0, 0),
)

reward = TextDefinition(text=": )", name="win", height=100, ori=90, pos=(0, 125))
noreward = TextDefinition(text=": |", name="lose", height=100, ori=90, pos=(0, 125))

response_collection = AutoAction(name="response", rl_label="action", key_dict={0: 0})

feedback = FeedBackRoutine(
    show_bar=False,
    feedback_stim={
        "win": reward,
        "zero": noreward,
    },  # Stimuli can be assigned to specific reward outcomes.
    rl_label="reward",
    show_feedbackstim=True,
    name="reward",
    duration=1.0,
    reward_text_template="",  # To not overload on switches: simply set the reward_text_templat to "" empty, to supress rendering.
    show_total_reward=False,
)

# Now we can put it all into a dictionary of dictionary. What we are doing here is to augment each state of the original graph, with "render" information.
cc_render = {
    0: {
        "render": [
            PresentationRoutine(
                stimulus_definitions=[fixation], name="fixation", duration=0.5
            ),
            response_collection,
        ]
    },
    1: {
        "render": [
            PresentationRoutine(
                stimulus_definitions=[stimulus1],
                name="stim",
                rl_label="obs",
                duration=1.0,
            ),
            PresentationRoutine(
                stimulus_definitions=[fixation], name="delay", duration=1.0
            ),
            feedback,
        ]
    },
    2: {
        "render": [
            PresentationRoutine(
                stimulus_definitions=[stimulus2],
                name="stim",
                rl_label="obs",
                duration=1.0,
            ),
            PresentationRoutine(
                stimulus_definitions=[fixation], name="delay", duration=1.0
            ),
            feedback,
        ]
    },
}


# %%
from rewardgym.environments import RenderEnv

cc_env = RenderEnv(
    environment_graph=cc_graph,
    reward_locations=cc_rewards,
    name="conditioning",
    n_actions=1,
    render_backend="pygame-headless",
    info_dict=cc_render,
)

cc_env.setup(
    force_setup=True
)  # You might now see the pygame window pop up in your task-bar.
# Im necessary clean up:
cc_env.tracker.reset()
cc_env.context.clock.reset()

obs, info = cc_env.reset()

# We are using an AutoAction element - actions are automatically collected.

obs_next, reward, terminated, truncated, info = cc_env.step(
    cc_env.action
)  # action is stored in the environment
# You will need to execute the setup cell above to run again
cc_env.close()

# %%
n_events = sum([len(i.events) for i in cc_env.tracker.steps])
fig, axes = plt.subplots(1, n_events, figsize=(15, 5))
axes = axes.flatten()

c = 0
for st in cc_env.tracker.steps:
    for ev in st.events:
        if ev.frame is not None:
            axes[c].imshow(ev.frame)
            axes[c].set(
                title=f"Duration: {ev.duration}, Name: {ev.name}",
            )
            axes[c].axis("off")
            c += 1

if c < len(axes):
    for i in range(c, len(axes)):
        axes[i].axis("off")

plt.tight_layout()

# %% [markdown]
# The classical conditioning setting is a bit 'boring' because we are not collecting responses but only do a presentation on the screen.
#
# But we likely want to have more control over it. Especially, if we have human participants who cannot play the game for days on end to really perceive what a probability of 0.8 feels like.
#
# To help with this we can introduce conditions in the `reset` step.
#
# Conditions are dictionaries, that tell the environment what should happen in this episode.
#
# To unpack the `'CS+_1'` example `{0: {0 : 1}, "reward": 1}` from below:
# If the agent is in location `0`, action `0` (here it is the auto action), will lead to node `1` for certain. The `reward` in that episode is `1`. This means, that we have removed all uncertainty from the environment. It also means that one can use condition dictionaries to overwrite the entire experiment. For example `{0: {0: 2}, "reward": 20000}` is possible, even though location `2` usually has a reward of `0` with probability `1.0`.
#
# Next to the condition dict, it might also make sense to change the durations of specific stimuli.

# %%
condition_dict = {
    "CS+_1": {0: {0: 1}, "reward": 1},
    "CS+_0": {0: {0: 1}, "reward": 0},
    "CS-": {0: {0: 2}, "reward": 0},
}

# no randomization (for demonstration purposes):
conditions = ["CS+_1", "CS+_1", "CS+_1", "CS+_0", "CS-"]
delay_durations = [0.5, 1.0, 0.25, 0.75, 1.0]

cc_env = RenderEnv(
    environment_graph=cc_graph,
    reward_locations=cc_rewards,
    name="conditioning",
    n_actions=1,
    render_backend="pygame-headless",
    info_dict=cc_render,
)

cc_env.setup()

for trial, condition_label in enumerate(conditions):
    cc_env.context.logger.set_trial_time()
    cc_env.context.logger.update_trial_info(
        trial_type=condition_label, trial=trial
    )  # Convenience function to set logging STATES.

    # We here set the duration of the "delay" routine:
    cc_env.info_dict[1]["render"][1].duration = delay_durations[trial]
    cc_env.info_dict[2]["render"][1].duration = delay_durations[trial]

    done = False
    obs = cc_env.reset(
        condition=condition_dict[condition_label]
    )  # At the start of each episode or trial, the environment is reset (location=0) and the observation is
    # being returned.
    while not done:
        obs_next, reward, terminated, truncated, info = cc_env.step(cc_env.action)
        done = (
            terminated or truncated or cc_env.action is None
        )  # Check if the trial has ended.

cc_env.close()

# %%
cc_data = pd.DataFrame(cc_env.context.logger.get_data_file())
cc_data.query("event_type == 'reward'")[
    ["trial_type", "onset", "current_location", "reward", "trial"]
]

# %%
cc_data = pd.DataFrame(cc_env.context.logger.get_data_file())
cc_data.query("event_type == 'delay'")[["trial_type", "onset", "duration", "trial"]]

# %% [markdown]
# These two examples show that it is straightforward to assert full control over the environment.

# %% [markdown]
# # Action Spaces
#
# Unfortunately, rewardGym needs to deal with multiple action spaces that can be present at any one time. This is primarily due to the mapping of behvioral responses to indices and the possibility of reduced action spaces.
#
# The `rewardgym.environments.env_parts.ActionLayout` class has the definition its documentation, but I will try to lay it out in cleaner words here.
#
# **The vanilla case:** How do actions work in general? `rewardgym` defines an action as the index to list of possible transitions in the graph. If we take the bandit example again:
#
# ```python
# bandit_graph = {
#     0: [1, 2],
#     1: [],
#     2: [],
# }
# ```
# An action of `0` would mean transition to location `1` and an action of `1` would mean transition to location `2`. Internally the graph is being unpacked to make the action - transition mapping explict:
#
# ```python
# bandit_graph = {0: {0: 1,
#                     1: 2},
#                 1: [],
#                 2: []}
# ```
#
# This is what we call the `graph-action`, i.e. the coded transition inside of the graph. Usually in an experiment, a routine would have a `key_dict`, that then maps key(s) to `action`s, e.g.: `{"left": 0, "right": 1}`.
#
# **Special cases**: In most cases the `action` and the `graph-action` are the same. However, when setting `reduced_actions` in the Environment creation, the graph will be restructured using conditions or at each trial. This is the case in the `risksensitive` task, where there are 5 transitions, but usually only two (or when providing conditions, one) stimuli (`reduced_actions=2`) on the screen.
#
# ```python
# rst_graph = {0: [1, 2, 3, 4, 5],
#              1: [],
#              2: [],
#              3: [],
#              4: [],
#              5: [],
#             }
# ```
#
# This means, at each trial the graph is reduced to a random sample of transitions (e.g.):
#
# ```python
# rst_graph = {0: [3, 1],
#              1: [],
#              2: [],
#              3: [],
#              4: [],
#              5: [],
#             }
# ```
# and we still have a `{"left": 0, "right": 1}` dictionary. There is a tripple mapping now: `left` -> `0` -> `4`. The `action` (`0`) of the `key` (left) is still to indicate the position in the reduced graph. And `graph-action` is still indicating the actual transition. While this is important to keep in mind for programming experiments, but internally `rewardgym.environments.env_parts.ActionLayout` takes care of all mappings and I recommend using it. E.g. `layout.graph_to_key[4]` will take you to `left` directly. The reduced action space is returned when using `env.step` or `env.reset` in the `info` dictionary, which also returns the `ActionLayout`. All agents implemented in `rewardgym` take `available_actions` for action selection, which is used to set the probability of not available Q-values to 0, so that they are not considered in the softmax. The agents, however, return the `graph-action`, which is also expected by `env.step`.
#

# %% [markdown]
#     This class contains and creates the different level mappings in the
#     toolbox.
#     The first mapping is from available actions to exposed actions.
#     To recap the graph:
#     A non terminal node is associated with a list of follow nodes, which
#     are indexed by their list position.
#     E.g. 0: [1, 2], indicates that action 0 goes to state 1  and action
#     1 goes to state 2.
#     In most cases, the graph-action maps directly to the agents actions.
#     E.g. agent issues 0 -> 0 in the graph space.
#     There are environments, where the action space is reduced:
#     E.g. 0: [1, 2, 3, 4], but only two actions are available (for example
#     only two choices). So a mapping might be 0 -> 3, 1 -> 1 (if [3, 1] are available).
#
#     self.graph_to_action does the mapping 3 -> 0 and self.action_to_graph the
#     mapping 0 -> 3.
#
#     Adding a key-dictionary introduces the mapping of the agent, as index in the available
#     action list: {left: 0, right: 1}.
#
#     self.graph_to_key, takes one from 3 -> [left], self.key_to_graph from left -> 3.
#     self.action_to_key takes one from 0 -> [left] and self.key_to_action is only a more
#     verbose mapping of left -> 0 and right -> 1.
#     Pay attention to the lists.
#
