# The swarm

How the agents of Hive-Orbit decide, what they say to each other, and what comes out of it.

- [Overview](#overview)
- [Type of simulation](#type-of-simulation)
- [Agents](#agents)
- [Communication](#communication)
- [Catalogue of the messages](#catalogue-of-the-messages)
- [Collective decisions and emergence](#collective-decisions-and-emergence)
- [Limits of the model](#limits-of-the-model)
- [Where it is in the code](#where-it-is-in-the-code)

## Overview

Hive-Orbit simulates a swarm of autonomous ships that mine asteroids and build a Dyson ring around a star, with no central coordinator. Each agent decides with what it sees, what it remembers and what the others tell it. The complete ring is the result of these local decisions.

The cycle feeds itself, which makes it a positive feedback: **Miners** dig, **Haulers** carry the ore, **MegaStations** turn it into collectors, and the **collectors** give the energy that recharges the ships and builds more of them. Queues at the terminals, batteries and deposits that run out are the negative feedbacks that slow it down.

| Agent | How many | Task | Life |
| --- | --- | --- | --- |
| Miner | 10 at the start, then as many as needed | find deposits and dig | until it is lost |
| Hauler | 14 at the start, then as many as needed | carry ore, help the ships without energy | until it is lost |
| MegaStation | 1 to 4 | assign its terminals, build, upgrade itself, found other stations | permanent |
| Collector | one for each slot, 120 in `base` | choose a slot of the ring and give energy | once installed, it decides nothing more |
| Founder | one for each new station | reach the place it is told and open there | becomes a MegaStation |

Numbers in this document are the defaults of the `base` scenario. Almost all of them are [parameters](../README.md#parameters) that can be changed. Names in `fixed width` are those of the code.

## Type of simulation

It is an agent-based model (ABM) in discrete time and continuous two-dimensional space, made with Mesa 3. The agents take discrete decisions, once per tick. The ships move by physics: orbits, gravity, thrust, energy spent.

| Aspect | Choice |
| --- | --- |
| Time | fixed steps: a tick is the unit of time of the whole system |
| Perception | synchronous: all agents see the same instant |
| Action | asynchronous: one agent at a time, in a random order that changes at each tick |
| Communication | a message sent in one tick arrives in the next |
| Space | continuous: a disc around the star, and a ship that leaves it is lost |
| Randomness | one seed: the same seed and the same parameters give the same simulation |
| Population | open: stations build ships, and ships can be lost |
| Observer | it measures every 50 ticks, and no agent knows those measures |

### What happens in a tick

1. The network delivers the messages of the previous tick to those who are still in range.
2. All agents run `perceive`: they read their mail, the beacons and the marks nearby, and the physical events that concern them.
3. All agents run `act`, in random order: they answer messages, change state, ask the engine for an action.
4. The physics engine advances by one tick: guidance, avoidance, motion, contacts, arrivals. The agents will perceive its events in the next tick.
5. The energy gathered by the ring reaches the warehouses of the stations.

Since `perceive` and `act` are apart, those who act first gain nothing from what they see. Since the order is random, it is not always the same agent that comes first when two ships want the same place.

### The environment

| Element | What it holds | Who sees it |
| --- | --- | --- |
| Asteroids (90) | position and spectral class, C, S or M, each with its own proportions of metal and silicate | everybody |
| Deposit | grade and share left. Rich ones are rare | only the Miner that digs there |
| Beacon | the latest measure that a Miner has written on that asteroid | ships within radio range |
| Mark | when a Hauler was last waiting at that asteroid | ships within radio range |
| Ring | which slots are free | stations and collectors |
| Warehouse | metal, silicate and energy of a station | only that station |

In the terms of Wooldridge the environment is **partially observable**, **dynamic**, **continuous** and, for a single agent that cannot foresee what the others do, **non-deterministic**. The `planetary` scenario has planets and moons, 200 asteroids and 270 slots. The world changes, the rules do not.

## Agents

Every agent is a hybrid one. It has reactive rules, such as going home when the energy is only just enough, and it computes and draws lots when it has to decide where to go or what to build. A ship has one finite-state machine. A MegaStation has four, which work in parallel.

### What a ship knows

| Knowledge | Where it comes from | How far it is trusted |
| --- | --- | --- |
| Sites: grade and share left | its own measures, beacons, reports of other ships | the weight falls to 1/e in 6,000 ticks |
| Cargo that waits at an asteroid | beacons, reports, calls for transport | falls to 1/e in 1,500 ticks, ignored after 2,500 |
| Marks of the Haulers | its own, those nearby, reports of other ships | their effect falls to 1/e in 800 ticks |
| Needs, queue and terminals of each station | announcements of the station, repeated by the Haulers | the queue falls to 1/e in 1,500 ticks |
| Itself | energy, cargo, position | exact |

Of two pieces of news about the same thing, the latest counts. No ship belongs to a station: it goes home where it expects to be served first, adding the time of the trip to the queue it knows of.

### States that ships share

Going home, docking and rescue work in the same way for Miners and Haulers.

```mermaid
stateDiagram-v2
    work: work of a Miner or a Hauler
    work --> leaving: decides to go home
    leaving --> homeward: finds a route
    leaving --> stranded: no station within reach
    homeward --> queueing: arrives at the station
    homeward --> stranded: out of energy
    stranded --> homeward: a station is now within reach
    stranded --> leaving: a Hauler has given it energy
    queueing --> assigned: inform, a terminal
    assigned --> queueing: failure, too late
    assigned --> docking: the lane is free
    docking --> docked: docked
    docked --> work: served
```

| State | What the ship does |
| --- | --- |
| `leaving` | wants to go home but cannot leave now: tries again every 20 ticks |
| `homeward` | is on its way to the station it has chosen |
| `queueing` | is in the waiting area. Once in the inner ring, it asks for a terminal |
| `assigned` | has a terminal, and waits until the lane is free |
| `docking` | follows the reserved lane |
| `docked` | unloads and recharges at the same time |
| `stranded` | has no energy to move, and asks for help |

- **From any trip** a ship becomes `stranded` if the battery is no longer enough: it uses what is left to stop in a circular orbit, where it is easier to reach.
- **From any trip** a ship becomes `idle` if its destination no longer exists, for example a derelict that somebody else has already helped.
- **From a terminal** it leaves with an empty hold, and with a full battery or, after 400 ticks, with at least 67% of it.

### Miner

It looks for a deposit, digs, calls a Hauler before its hold is full, and leaves the site when it yields little in comparison with the others it knows.

```mermaid
stateDiagram-v2
    state "to-site" as to_site
    state explore <<choice>>
    docked --> explore: served
    idle --> explore: has to choose
    explore --> exploring: explore
    explore --> to_site: exploit
    exploring --> digging: lands
    to_site --> digging: lands
    digging --> full: hold full
    full --> digging: cargo collected
    digging --> idle: poor site, hold at most half full
    digging --> leaving: just enough energy, or poor site and more than half a hold
    full --> leaving: 600 ticks without a contract
    idle --> leaving: low energy
```

**Explore or exploit.** A Miner gives each site it knows a value *v*: grade × share left × usefulness for the station × freshness of the news. If *b* is the value of the best one, it exploits a known site with this probability:

$$P(\text{exploit}) = \frac{b^2}{b^2 + \theta^2}, \qquad \theta \in [0.1,\ 0.3]$$

Each Miner draws its own threshold θ when it is built. So some of them tend to explore and others to exploit, and nobody assigns the roles.

**Which site.** It draws three candidates with a probability proportional to *v*³ × nearness, as ants do with pheromone, and leaves for the one with the best ratio between value and energy of the trip. When it explores, the candidates are the asteroids it knows nothing about, and nearness counts more.

**When to leave.** The rules apply in this order:

1. If a Hauler has a contract with it, it stays: the Hauler may bring some energy too.
2. If its energy falls to the least it needs to go home, it leaves.
3. If it is waiting for answers to a call, it stays.
4. If its hold has been full for 600 ticks and nobody comes, it carries the cargo by itself.
5. If the site yields less than 45% of the average of all the sites, as it knows or expects them, it leaves.

### Hauler

It waits where it expects to find cargo, answers the calls and helps the ships that cannot move.

```mermaid
stateDiagram-v2
    state "to-miner" as to_miner
    state "to-rescue" as to_rescue
    state contract <<choice>>
    docked --> patrolling: served, chooses a zone
    idle --> patrolling: chooses a zone
    idle --> leaving: low energy
    patrolling --> listening: arrives
    listening --> patrolling: has waited in vain
    listening --> leaving: hold almost full, or low energy
    patrolling --> contract: accept-proposal
    listening --> contract: accept-proposal
    contract --> to_miner: transport
    contract --> to_rescue: rescue
    to_miner --> loading: meeting
    to_rescue --> loading: meeting
    loading --> listening: transport done
    loading --> leaving: rescue, has taken cargo
    loading --> idle: rescue, has handed over cargo
```

**Where to wait.** A Hauler either goes where it has heard of cargo, or looks near asteroids of a promising class. The sign *s* is the strongest it knows: the cargo that waits, as a share of the hold of a Miner, weighted by the freshness of the news and by the marks. It follows the news with this probability, and if that way fails it tries the other one:

$$P(\text{follow}) = \frac{s^2}{s^2 + \theta^2}, \qquad \theta \in [0.3,\ 0.7]$$

Each Hauler draws its own threshold θ when it is built, as Miners do, so they do not all make the same choice.

**Marks.** While it waits at an asteroid, a Hauler leaves a mark there, and renews it every 100 ticks. The mark repels the others: a fresh one leaves an asteroid only 2% of its appeal. It evaporates, and after 800 ticks the asteroid has 63% of its appeal back. Pharaoh's ants do something similar, with a pheromone that repels on the trails that are not worth following ([Robinson et al., 2005](https://doi.org/10.1038/438442a)).

- **One commitment at a time**: a Hauler that has already made an offer refuses the other calls, with the reason `busy`. An offer holds for 12 ticks.
- **Reserve**: for a transport it never promises the energy that it needs to go home with a full hold, nor goes below 27.5% of its battery.
- **Going home**: with 75% of the hold, or after waiting for 400 ticks with more than 40%. If it knows that at least 4 ships are in the queue of the station, it waits until it has 75%.
- **Rescue**: worth it if the cargo at stake and the value of the ship pay for the trip and for the energy given. It can take the cargo of the derelict or hand over its own and go on collecting. It also accepts a rescue while it is `homeward`.
- **If the Miner leaves first**, the contract fails and the Hauler is `patrolling` again, towards the same asteroid.
- **If it is already beside the Miner**, it goes straight from `listening` to `loading`.

Only 60% of the energy given to another ship arrives. Help has a cost, so every offer is worked out first.

### Collector and founder

Their life as ships has an end: they choose or are told a destination, reach it, and stop moving.

```mermaid
stateDiagram-v2
    direction LR
    state Collector {
        direction LR
        state "to-ring" as to_ring
        state "idle" as c_idle
        [*] --> c_idle
        c_idle --> to_ring: chooses a slot
        to_ring --> installed: arrives
    }
    state Founder {
        direction LR
        state "to-place" as to_place
        state "idle" as f_idle
        [*] --> f_idle
        f_idle --> to_place: is told the place
        to_place --> opening: arrives
        opening --> MegaStation: 120 ticks
    }
```

- **Collector**: it compares four free slots drawn at random. A slot weighs 1, plus 8 for each neighbour already taken, because a collector gathers 100% of its power between two neighbours and 70% alone. With more than one station, it chooses inside the arc that they have agreed on.
- **Founder**: the station that built it tells it the place. It goes there and opens in 120 ticks. A new MegaStation of level 1 takes its place, with energy to start and the materials for its first collector.
- **Without energy** they become `stranded` and, once helped, `idle` again.

### MegaStation

It manages only what it owns: terminals, warehouse, bays. It gives no orders to the ships and does not know where they are. These four state machines have no names in the code: they come out of the fields of `Terminals`, `Production`, `Arcs` and `Upgrading`.

**1. Terminals**, one machine for each

```mermaid
stateDiagram-v2
    direction LR
    free --> assigned: inform, to the ship chosen
    assigned --> free: failure, after 120 ticks
    assigned --> busy: the ship enters
    busy --> free: the ship leaves
```

**2. Production**

```mermaid
stateDiagram-v2
    direction LR
    choosing --> saving: a goal is drawn
    saving --> choosing: goal expired or dropped
    saving --> building: resources and a free bay
    building --> choosing: at once, while the bay works for 40 ticks
```

**3. Arc of the ring**, only with more than one station

```mermaid
stateDiagram-v2
    direction LR
    state "no arc" as none
    none --> proposed: propose
    proposed --> none: reject-proposal, or cancel
    proposed --> agreed: all accept, or 5 ticks
    agreed --> none: inform, the collector has left
```

**4. Level**

```mermaid
stateDiagram-v2
    direction LR
    open --> preparing: pays the cost
    preparing --> closed: parts ready, after 200 ticks in a bay
    closed --> open: next level, 120 ticks after the last ship has left
```

**Who docks.** The priority of a ship adds three terms: 2 if it has less than 0.5 of energy, the share of its hold that is full, and the ticks it has waited divided by 500. Waiting raises the priority, so nobody stays in the queue for ever.

**What to build.** Each goal has a stimulus *s* and a threshold θ. The response is the one of the threshold model that describes the division of labour among ants, and the station draws its goal with a probability proportional to it:

$$R = \frac{s^2}{s^2 + \theta^2}$$

| Goal | Stimulus | θ | Metal, silicate, energy |
| --- | --- | --- | --- |
| Collector | how much the energy that leaves exceeds the one that arrives, at least 0.35 | 0.3 | 1, 3, 2.5 |
| Miner | Haulers that dock with an empty hold | 0.6 | 3, 1, 8 |
| Hauler | Miners that dock with a full hold | 0.6 | 3, 1, 14 |
| Level 2 | share of its cost that the level pays back in 1,000 ticks | 0.25 | 8, 8, 15 |
| Level 3 | the same | 0.25 | 12, 12, 25 |
| Founder | 4 while the terminals are at least 75% in use on average, only at the last level | 4 | 13, 15, 37 |

- **The queue holds back new ships**: with 1.5 ships waiting, the response for Miners and Haulers is halved. While less energy arrives than leaves, it falls to 30%.
- **Energy comes first**: except for a collector, no goal is considered unless the warehouse already has the energy to pay for it.
- **Goals expire** after 1,500 ticks, or 4,000 for a level or a founder. One is dropped at once if the recharges use up its energy. A ship already in a bay is always completed.
- **If stations cannot upgrade**, it is the queue that leads to a founder: at least 2.5 ships on average.

**Levels.** A station goes from 2 terminals and 1 bay to 4 and 2, then to 6 and 4. From the same unit of ore it makes 1, 1.25 and 1.5 units of material.

## Communication

Agents talk with short-range FIPA-ACL messages, and influence each other without messages too, through the traces they leave in the environment. No channel reaches everybody.

| Channel | Range | What it is for |
| --- | --- | --- |
| Radio | 200 units in `base`, 960 in `planetary` | all the messages of the ships, also with the stations |
| Bridge between stations | the whole system | agreements on the ring, news of a new station |
| Beacons (stigmergy) | the same as the radio | a Miner writes what the site yields, and the beacon stays when it leaves |
| Marks (stigmergy) | the same as the radio | a Hauler that waits at an asteroid keeps the others away, until the mark evaporates |
| Motion of the other ships | 40 ticks of travel | each ship moves aside a little to avoid the others |

### The way of a message

1. The sender names the receivers: as a rule, the ships of the right kind that are in range at that moment.
2. The message stays in the network for one tick.
3. At the next tick the network checks the distance again, and delivers it only to those still in range.
4. The sender does not know who has missed it. That is why every conversation has a deadline.

A Hauler that comes and goes carries the news with it: it repeats the needs of the stations to those it meets in the belt. So information travels farther than the radio, with a delay.

### Structure of a message

It follows [FIPA ACL Message Structure, SC00061G](http://www.fipa.org/specs/fipa00061/), which only requires `performative`. Here sender, receivers, content, ontology and conversation are always present too.

| Parameter | Use in Hive-Orbit |
| --- | --- |
| `performative` | the communicative act: what the sender wants to obtain |
| `sender`, `receiver` | names such as `miner-23` or `MegaStation-2` |
| `content` | a JSON object of the `hive-orbit` ontology |
| `language`, `encoding`, `ontology` | always `json`, `utf-8`, `hive-orbit` |
| `protocol` | one of the three protocols, missing in the news |
| `conversation-id` | the same in all the messages of a conversation |
| `reply-with`, `in-reply-to` | tie an answer to the message it answers |
| `reply-by` | the last tick to answer |
| `reply-to` | in the structure, but never used: answers always go to the sender |

A real proposal, from the `base` simulation with seed 1 (cargo rounded):

```json
{
  "performative": "propose",
  "sender": "hauler-2",
  "receiver": ["miner-23"],
  "content": {"concept": "offer", "arrival": 586, "cargo": 1.18, "energy": 0.0},
  "language": "json",
  "encoding": "utf-8",
  "ontology": "hive-orbit",
  "protocol": "fipa-contract-net",
  "conversation-id": "miner-23:1",
  "reply-with": "hauler-2:2",
  "in-reply-to": "miner-23:1",
  "reply-by": 493
}
```

### Contract Net: transport and rescue

Whoever needs a service calls for proposals, and whoever can provide it says on what terms. A Miner looks for a transport, a ship without energy looks for help. This is a transport; dashed arrows are the alternative outcomes.

```mermaid
sequenceDiagram
    participant M as Miner (initiator)
    participant H as Haulers in range (participants)
    Note over M: tick 0
    M->>H: cfp: pick-up (where, how much cargo, energy wanted)
    Note over H: tick 1
    H->>M: propose: offer (arrival, cargo taken, energy given)
    H-->>M: refuse: reason
    Note over M: tick 6, it chooses
    M->>H: accept-proposal, to the earliest arrival
    M-->>H: reject-proposal: reason, to the others
    Note over H: from tick 7, the trip,<br/>then 40 ticks beside the Miner
    H->>M: inform: offer (what it has really taken and given)
    H-->>M: failure: reason
    M-->>H: cancel, no longer needed or too late
```

The Hauler chosen has a limit: 1.2 times what it promised, plus 50 ticks. Then the caller cancels the contract and can call again. In a rescue the winner is the one that hands over more cargo, or takes less, and then the one that arrives first.

### Request and Propose: terminals and arcs

A terminal belongs to the station, so a ship requests it.

```mermaid
sequenceDiagram
    participant S as Ship
    participant T as Station
    S->>T: request: dock (cargo and energy)
    T->>S: agree: dock, you are on the list
    T-->>S: refuse: no-route, you are not waiting here
    T->>S: inform: terminal (its number)
    T-->>S: failure: late, 120 ticks without entering
```

The ring belongs to nobody, so a station proposes and the others accept or reject.

```mermaid
sequenceDiagram
    participant A as Station
    participant B as Other stations
    A->>B: propose: fill-arc (from which slot, how many)
    B->>A: accept-proposal, no conflict with my arc
    B-->>A: reject-proposal: taken, it overlaps with mine
    A->>B: inform: the collector has left, the arc is open again
    A-->>B: cancel, I give up the arc
```

If two stations propose some of the same slots in the same tick, both apply the same rule: the one that has built fewer collectors wins, then the name decides. So they reach the same conclusion without a referee. Whoever does not answer within 5 ticks consents.

### What follows the standard and what does not

The sequences are those of FIPA [Contract Net](http://www.fipa.org/specs/fipa00029/) (SC00029H), [Request](http://www.fipa.org/specs/fipa00026/) (SC00026H) and [Propose](http://www.fipa.org/specs/fipa00036/) (SC00036H). As in the standard, a proposal after the deadline is rejected, here with the reason `late`, and a `cancel` is answered with an `inform`.

| Difference | Reason |
| --- | --- |
| The content is JSON with its own ontology, not FIPA-SL | easy to read and to validate |
| `reply-by` is a tick, not a date | the time of the simulation is in ticks |
| No FIPA platform with yellow pages (DF) and a register (AMS) | agents find each other because they are near, as in a swarm |
| In Propose, silence means consent | a silent station must not block the others |
| Propose ends with `inform` or `cancel` | that is how the arc granted is given back |

## Catalogue of the messages

A message is a pair: an act (`performative`) and a content. The same `inform` can announce a queue, a terminal or a job done, so the meaning is in the content and in the conversation. The tables write the pair as `act` · `content`.

In a `base` simulation of 40,000 ticks (seed 1) the agents sent 8,523 messages: 4,436 of Contract Net, 2,694 of news and 1,393 for the terminals. Of 25,566 deliveries, 41 failed because the receiver had gone out of range.

### Transport of cargo (Contract Net)

| Message | From → to | When | Meaning and effect |
| --- | --- | --- | --- |
| `cfp` · `pick-up` | Miner → Haulers in range | the hold will be full within 250 ticks; at most every 40 ticks | "Who collects my cargo?" It gives asteroid, cargo, digging rate and, if the battery is below 58%, the energy wanted. Whoever hears it remembers that there is cargo there, even if it refuses |
| `propose` · `offer` | Hauler → Miner | at once | "I arrive at tick X, take Y, give Z of energy." It binds the Hauler for 12 ticks |
| `refuse` · `reason` | Hauler → Miner | at once | "I cannot", and why |
| `accept-proposal` · `offer` | Miner → Hauler | after 5 ticks of collecting offers | "I choose you." The Hauler leaves |
| `reject-proposal` · `reason` | Miner → Hauler | with the acceptance, or to a late proposal | "I have chosen another" (`outbid`) or "you are late" (`late`). The Hauler is free again |
| `inform` · `offer` | Hauler → Miner | once the cargo has moved | "Done", with the real quantities. The Miner digs again |
| `failure` · `reason` | Hauler → Miner | if the job becomes impossible | "I can no longer do it." The Miner can call again |
| `cancel` · `pick-up` | Miner → Hauler | the Miner leaves, or the time promised has passed | "No longer needed." The Hauler drops the job and confirms with an `inform` of zero quantities |

### Rescue (Contract Net)

The acts are those of the transport. What changes is the content of the call and how the winner is chosen.

| Message | From → to | When | Meaning and effect |
| --- | --- | --- | --- |
| `cfp` · `rescue` | stranded ship → Haulers in range | every 50 ticks; the interval doubles up to 400 if somebody hears but nobody accepts | "I cannot move, help me." It gives position, velocity, cargo and energy left |
| `propose` · `offer` | Hauler → stranded ship | if the rescue pays for itself | a positive cargo is what it takes, a negative one what it hands over |
| `inform` · `offer` | Hauler → stranded ship | as soon as it arrives | "I have given you energy." The ship can move again |

### Docking (Request)

| Message | From → to | When | Meaning and effect |
| --- | --- | --- | --- |
| `request` · `dock` | ship → station | the ship is in the inner waiting ring | "I would like to dock." It gives cargo and energy, which decide the priority |
| `agree` · `dock` | station → ship | at once | "You are on the list" |
| `inform` · `terminal` | station → ship | a terminal is free and the ship has the highest priority | "Go to terminal N." It holds for 120 ticks |
| `failure` · `reason` | station → ship | the ship has not entered in time | "The terminal has expired" (`late`). The ship goes back to the queue and asks again |
| `refuse` · `reason` | station → ship | the ship is not in the waiting area of that station | "Not here" (`no-route`) |

### Arcs of the ring (Propose)

| Message | From → to | When | Meaning and effect |
| --- | --- | --- | --- |
| `propose` · `fill-arc` | station → other stations | it has the resources for a collector | "I would like to use these slots", up to 6 in a row |
| `accept-proposal` · `fill-arc` | station → proposer | no conflict | "Go ahead." Whoever accepts will not use those slots |
| `reject-proposal` · `reason` | station → proposer | it overlaps with its own arc | "They are already mine" (`taken`). The proposer cancels and chooses another arc |
| `inform` · `fill-arc` | station → other stations | the collector has left | "I have finished." The slot chosen is taken, the others are free again |
| `cancel` · `fill-arc` | station → other stations | a rejection, or another goal | "I give up." The whole arc is free again |

### News (`inform` without a protocol)

They expect no answer. For needs, sites and marks, whoever receives them updates what it knows only if the news is more recent than its own.

| Content | From → to | When | Meaning |
| --- | --- | --- | --- |
| `need` | station → ships in range | every 50 ticks | how much metal and silicate are missing (from 0 to 1), ships in the queue, number of terminals |
| `need` | Hauler → ships in range | when it arrives at an asteroid | repeats what it knows of each station |
| `site-report` | ship in the queue or at a terminal → ships in range | every 100 ticks | the 8 sites it has the latest news about (grade, share left, cargo that waits) and the 8 latest marks of Haulers |
| `fill-arc` | station → its new collector | when it leaves the bay | in which arc to choose a slot |
| `found` | station → its founder | when it leaves the bay | where to open the new station |
| `found` | station → other stations | when it starts to build the founder | "I will do it": the others wait 3,000 ticks before they found one |

The `site-report` does what the dance does for the bees: whoever comes back to the hive tells where it is worth going.

### Messages not understood

If the content is not in the ontology, or makes no sense at that moment, the agent answers `not-understood`. Nobody ever answers a `not-understood` with another one, or two agents would go on for ever.

### Reasons

| Code | Meaning |
| --- | --- |
| `busy` | it already has a commitment, or is not in a state in which it can accept |
| `no-hold` | less than 0.5 units of room in the hold |
| `low-energy` | it would not have enough energy left to go home |
| `no-route` | there is no route at this moment, or, from a station, the ship is not waiting there |
| `not-worth-it` | the rescue costs more than it is worth |
| `gone` | the other ship is no longer there |
| `late` | a proposal, an acceptance or a terminal after its deadline |
| `outbid` | there was a better offer |
| `taken` | the slots are in the arc of another station |
| `not-understood` | unknown content, or out of place |

## Collective decisions and emergence

No agent knows the plan, because there is none. How many ships there are, which sites are mined, how the ring grows and when a station is founded all emerge from local rules.

| Mechanism | Who uses it | Model it refers to | Collective effect |
| --- | --- | --- | --- |
| Individual threshold between exploring and exploiting | Miner | foraging bees, ABC | part of the swarm is always looking for new sites |
| Random choice weighted by value and nearness | Miner, Hauler | ants, ACO | ships spread out instead of all going to the same place |
| Beacons on the asteroids | all ships | stigmergy: the weight falls with age, as pheromone evaporates | the environment remembers what a Miner has found |
| Marks that repel | Hauler | pheromone that repels, in Pharaoh's ants | Haulers spread out instead of following the same beacon |
| Individual threshold to follow the news | Hauler | response thresholds | some look for cargo that nobody has told them about |
| Reports among those who wait | Miner, Hauler | dance of the bees | the station becomes a place where news is exchanged |
| Leaving a site that yields less than the average | Miner | marginal value theorem | deposits are emptied gradually and visited again |
| Response thresholds | MegaStation | division of labour among ants | the fleet adapts: more Miners or more Haulers, whichever is missing |
| Call for proposals | Miner, Hauler, stranded ships | Contract Net | the job goes to whoever can do it best at that moment |
| Preference for slots beside others | Collector | nests of the wasps | the ring grows in blocks, which yield more |
| Agreement on the arcs | MegaStation | distributed consensus | two stations do not use the same slots |
| Moving aside | all ships | separation in flocks | traffic flows without a controller |

### Feedbacks

- **Positive**: more collectors give more energy, so more ships, more ore and more collectors.
- **Negative, the queue**: more ships wait longer for a terminal, and the station stops building them.
- **Negative, the marks**: an asteroid where a Hauler waits attracts fewer Haulers, which holds back the positive feedback of the beacons.
- **Negative, the deposits**: digging makes the sites poorer, and the Miners move on.
- **Negative, the energy**: if the recharges use more than what arrives, the station prefers collectors to ships.

### Robustness

No ship is indispensable. A contract that is not honoured expires, a terminal that is not used becomes free, and the place kept for a founder that is lost can be used again. The parameter `ships.fault_rate` breaks batteries on purpose: in a run of 30,000 ticks at 0.0003 (seed 3), 21 ships became derelicts and 1 was lost. 29 rescues succeeded, because ships at rest that lack the energy to leave call for help too.

### How much cooperation counts

Both forms of cooperation make the ring faster. Contract Net counts most: without it there are 27 collectors instead of 59 after 20,000 ticks. The news about the sites, that is beacons and reports, completes the ring 2,900 ticks earlier.

Unless said otherwise, these runs use `base` with one initial station and the default parameters.

#### Contract Net

| Mean of 8 seeds, after 20,000 ticks | Collectors | Ore delivered |
| --- | --- | --- |
| All the mechanisms | 59 | 299 |
| Without Contract Net for the transport | 27 | 176 |

With the same seed, the result is worse without it with all 8 seeds. To repeat the runs:

```sh
python -m hive_orbit.simulation --seeds 1-8 --ticks 20000
python -m hive_orbit.simulation --seeds 1-8 --ticks 20000 --set behaviour.contracts.transport=false
```

#### News about the sites

Beacons and reports help the swarm, and marks and thresholds keep them from drawing all the Haulers to the same place. The last two were added after the first two, so the runs compare three versions of the rules.

| `base`, mean of 48 seeds | Half of the ring (tick) | Complete ring (tick) |
| --- | --- | --- |
| No news about the sites | 21,800 | 34,900 |
| Beacons and reports, always followed | 22,400 | 32,700 |
| With marks and thresholds too, as in the code | 21,700 | 32,000 |

- **The news helps in the end.** With the present rules the ring is complete 2,900 ± 1,210 ticks earlier than without news (95% interval), with 36 seeds out of 48. At half of the ring there is no difference that these runs can prove.
- **Marks spread the Haulers out.** Beacons alone make them crowd: when a Hauler arrives, there is already another one on the asteroid 64% of the times. With marks and thresholds, 20%.
- **How much time that saves is less certain**: 700 ± 750 ticks on average, with 31 seeds out of 48, so it can still be chance.
- **In `planetary`** marks and thresholds bring the same arrivals from 52% to 11%. After 40,000 ticks there are 138 collectors instead of 132, again within chance (+5 ± 9, 32 seeds).
- **The effect is small** beside what changes from one seed to another: 8 seeds are not enough to see it.

The first two rows come from commit `f9bee97`, before marks and thresholds, the last one from the present rules. These parameters bring back the rules of the second row; adding `--set behaviour.news.beacons=false --set behaviour.news.reports=false` takes the news away too:

```sh
python -m hive_orbit.simulation --set behaviour.news.marks=false --set "behaviour.hauler.follow_threshold=[0.001,0.001]"
```

## Limits of the model

Some information reaches the agents straight from the simulator, without a message. It is listed here because a real system would need sensors or communication for it.

| Simplification | Consequence |
| --- | --- |
| Everybody knows the position and the class of all asteroids | exploring finds out the grade, not the position |
| The engine works out the duration and the cost of a trip before it starts | ships plan without errors: only traffic, contacts and faults make them wrong |
| Stations and collectors see which slots of the ring are free | the agreement is about intentions, not about the state of the ring |
| Stations know the list of the others, and whether a founder is on its way | they do not have to discover each other |
| The radio loses a message only because of the distance | no noise, no variable delay |
| Rules and parameters of the agents do not change over time | it is the swarm that adapts, not the individual: there is no learning |

## Where it is in the code

Paths start from `hive_orbit/`.

| Subject | File |
| --- | --- |
| States and rules that ships share | `agents/ships/ship.py` |
| Miner, Hauler, collector, founder | `agents/ships/`: `miner.py`, `hauler.py`, `collector.py`, `founder.py` |
| MegaStation | `agents/stations/`: `station.py`, `terminals.py`, `production.py`, `arcs.py`, `upgrading.py`, `founding.py` |
| Messages, ontology, network, Contract Net | `agents/messages/`: `acl.py`, `ontology.py`, `network.py`, `contract_net.py` |
| Order of the phases of a tick | `simulation/model.py` |
| Deposits, beacons, marks, warehouses | `simulation/environment.py` |
| Thresholds, times and margins of the decisions | `settings/behaviour.py` |

`python -m hive_orbit.simulation --list` shows all the parameters with their values and limits. The structure of the program is in [The software](software.md).
