"""The agents and what they say to each other."""
import json
from collections import Counter
from dataclasses import replace

import numpy as np
import pytest

from hive_orbit.agents.messages.acl import Message, Performative, Protocol
from hive_orbit.agents.messages.network import Network
from hive_orbit.agents.messages.ontology import (
    Because,
    Cargo,
    Dock,
    FillArc,
    InvalidContent,
    Mark,
    Need,
    Offer,
    PickUp,
    Reason,
    Rescue,
    Site,
    SiteReport,
    Terminal,
    decode,
)
from hive_orbit.agents.ships.ship import State
from hive_orbit.agents.stations.terminals import Request
from hive_orbit.physics import load_scenario
from hive_orbit.settings import load_settings
from hive_orbit.simulation import HiveOrbit

CARGO = Cargo(0.5, 1.0)
CONTENTS = [
    CARGO, Need("MegaStation", 0.2, 0.9, 3, 2, 50),
    SiteReport((Site("AST-001", 0.7, 0.9, 1.5, 40), Site("AST-002", 0.1, 1.0, 0.0, 7)), (Mark("AST-002", 30),)),
    PickUp("AST-001", CARGO, 0.004, 2.5), Rescue("hauler-3", (1.0, 2.0), (0.1, -0.2), CARGO, 0.1),
    Dock("MegaStation", CARGO, 3.0), Terminal(1), FillArc("MegaStation", 118, 6, 2), Offer(340, 1.5, 2.0), Because(Reason.BUSY),
]


def message(sender="miner-1", receivers=("hauler-2",), performative=Performative.INFORM, content=None, **more):
    content = Because(Reason.BUSY).encode() if content is None else content
    return Message(performative, sender, receivers, content, conversation_id="c", reply_with="r", **more)


@pytest.fixture
def model(monkeypatch):
    """A world with nobody but the station: each test adds the ships it needs."""
    monkeypatch.setattr("hive_orbit.simulation.model.load_scenario", lambda *a: replace(load_scenario(*a), ships=()))
    return HiveOrbit()


def the_station(model):
    station, = model.stations.values()
    return station


def at_an_asteroid(model, hull, asteroid, state, cargo=0.0, energy=None):
    """A new agent whose ship is already there."""
    ship = model.engine.add_parked_ship(hull, asteroid)
    model.add_ship(ship)
    agent = model.ships[ship]
    if energy is not None:
        model.engine.ships.energy[ship] = energy
    model.engine.ships.mass[ship] += cargo
    model.environment._add(ship, np.array([cargo / 2, cargo / 2]))
    agent.arrived()
    agent.enter(state)
    return agent


def neighbours(model):
    """Two asteroids, each in the range of the radio of the other."""
    pos = model.environment.positions()
    for k, a in enumerate(model.environment.asteroids.tolist()):
        near = np.linalg.norm(pos - pos[k], axis=1) < 0.5 * model.network.radius
        near[k] = False
        if near.any():
            return a, int(model.environment.asteroids[near][0])
    raise AssertionError


def run(model, ticks):
    """The messages and the events of some ticks."""
    messages, events = [], []
    for _ in range(ticks):
        model.step()
        messages += model.delivered
        events += model.events
    return messages, events


# --- the language ---------------------------------------------------------------------------


@pytest.mark.parametrize("content", CONTENTS, ids=lambda c: c.NAME)
def test_a_content_survives_the_journey_as_json(content):
    assert decode(json.loads(json.dumps(content.encode()))) == content


def test_numpy_numbers_are_numbers():
    assert decode(Offer(3, np.float64(1.5), 2).encode()) == Offer(3, 1.5, 2.0)


@pytest.mark.parametrize("content", [
    None, "cfp", {}, {"action": "dance"}, {"predicate": "offer"}, {"concept": ["offer"]},
    {"concept": "offer", "arrival": 3, "cargo": 1.0},  # a field is missing
    {"concept": "offer", "arrival": 3, "cargo": 1.0, "energy": 1.0, "price": 2},
    {"concept": "offer", "arrival": 3, "cargo": "1", "energy": 1.0},
    {"concept": "offer", "arrival": True, "cargo": 1.0, "energy": 1.0},
    {"concept": "offer", "arrival": 3, "cargo": float("nan"), "energy": 1.0},
    {"concept": "reason", "code": "because"},
    {"predicate": "site-report", "sites": [{"concept": "terminal", "number": 1}], "marks": []},
    {"predicate": "site-report", "sites": [], "marks": [Site("AST-001", 0.7, 0.9, 1.5, 40).encode()]},
])
def test_other_contents_are_refused(content):
    with pytest.raises(InvalidContent):
        decode(content)


def test_a_message_has_the_names_of_the_standard():
    d = message(protocol=Protocol.CONTRACT_NET, in_reply_to="q", reply_by=12).to_dict()
    assert d.keys() == {"performative", "sender", "receiver", "content", "language", "encoding", "ontology", "protocol",
                        "conversation-id", "reply-with", "in-reply-to", "reply-by"}
    assert d["protocol"] == "fipa-contract-net" and "protocol" not in message().to_dict()


def test_a_message_arrives_at_the_next_tick_to_those_in_range():
    places = {"miner-1": 0.0, "hauler-2": 9.0, "hauler-3": 11.0}
    network = Network(10.0, lambda name: np.array([places[name], 0.0]) if name in places else None)
    network.send(m := message(receivers=("hauler-2", "hauler-3", "hauler-4")))
    assert not network.inboxes
    assert network.deliver() == [m]
    assert network.inboxes == {"hauler-2": [m]} and network.lost == 2
    assert network.deliver() == [] and not network.inboxes


# --- the protocols --------------------------------------------------------------------------


def test_a_full_miner_has_its_cargo_collected_by_the_first_to_arrive(model):
    here, there = neighbours(model)
    model.environment._grade[here] = 0.3  # worth staying
    miner = at_an_asteroid(model, "miner", here, State.DIGGING, cargo=2.0, energy=2.0)
    haulers = [at_an_asteroid(model, "hauler", a, State.LISTENING) for a in (here, there)]
    messages, events = [], []
    while "transfer" not in [e.kind for e in events]:
        assert model.engine.tick < 400
        m, e = run(model, 1)
        messages, events = messages + m, events + e
    talk = [*messages, *run(model, 2)[0]]
    talk = [m for m in talk if m.conversation_id == next(m for m in talk if m.sender == miner.name).conversation_id]
    names = {h.name for h in haulers}
    offers = {m.sender: decode(m.content).arrival for m in talk if m.performative == Performative.PROPOSE}
    first = min(offers, key=offers.get)
    said = [(m.sender, m.performative.value, set(m.receivers)) for m in talk]
    assert offers.keys() == names and {m.protocol for m in talk} == {Protocol.CONTRACT_NET}
    assert said[0] == (miner.name, "cfp", names)
    assert sorted(said[3:5]) == [(miner.name, "accept-proposal", {first}), (miner.name, "reject-proposal", names - {first})]
    assert said[5:] == [(first, "inform", {miner.name})]
    # each answer says what it answers
    written = {m.reply_with for m in talk}
    assert all(m.in_reply_to in written for m in talk[1:])

    e = model.engine
    assert e.cargo(miner.ship) < 0.5 and e.cargo(model.ship_of(first)) > 1.5
    assert e.ships.energy[miner.ship] > 2.0  # the hauler has left it some energy
    assert miner.state == State.DIGGING and all(h.job is None for h in haulers)
    assert model.calls["transport served"] == 1


def test_a_miner_that_leaves_cancels_the_contract(model):
    here, there = neighbours(model)
    miner = at_an_asteroid(model, "miner", here, State.DIGGING, cargo=2.0)
    hauler = at_an_asteroid(model, "hauler", there, State.LISTENING)
    while hauler.state != State.TO_MINER:
        model.step()
    miner._leave()
    messages, _ = run(model, 3)
    kinds = [m.performative for m in messages if miner.name in (m.sender, *m.receivers) and m.protocol]
    assert kinds[:2] == [Performative.CANCEL, Performative.INFORM]
    assert hauler.job is None and not miner.transport.busy


def test_an_offer_that_comes_too_late_is_rejected(model):
    here, _ = neighbours(model)
    miner = at_an_asteroid(model, "miner", here, State.DIGGING)
    late = message("hauler-2", (miner.name,), Performative.PROPOSE, Offer(50, 1.0, 0.0).encode(),
                   protocol=Protocol.CONTRACT_NET)
    model.network.inboxes[miner.name].append(late)
    miner.perceive()
    miner.act()
    answer = model.network.outbox[-1]
    assert answer.performative == Performative.REJECT_PROPOSAL and answer.in_reply_to == late.reply_with
    assert decode(answer.content) == Because(Reason.LATE)


def test_what_is_not_understood_is_said_only_once(model):
    here, there = neighbours(model)
    miner = at_an_asteroid(model, "miner", here, State.DIGGING)
    hauler = at_an_asteroid(model, "hauler", there, State.LISTENING)
    model.network.send(message(miner.name, (hauler.name,), Performative.CFP, {"action": "dance"}))
    messages, _ = run(model, 6)
    answers = [m for m in messages if m.performative == Performative.NOT_UNDERSTOOD]
    assert [(m.sender, m.receivers) for m in answers] == [(hauler.name, (miner.name,))]


def test_a_ship_without_energy_is_helped(model):
    here, there = neighbours(model)
    stranded = at_an_asteroid(model, "hauler", here, State.STRANDED, cargo=3.0, energy=0.05)
    helper = at_an_asteroid(model, "hauler", there, State.LISTENING)
    while model.calls["rescue served"] == 0:
        assert model.engine.tick < 1500
        model.step()
    assert stranded.energy > 0.5 and helper.load == pytest.approx(3.0)
    for _ in range(200):
        model.step()
    assert stranded.state in (State.HOMEWARD, State.QUEUEING, State.LEAVING)


def test_a_full_hauler_hands_its_cargo_to_an_empty_ship_and_goes_on(model):
    here, there = neighbours(model)
    stranded = at_an_asteroid(model, "hauler", here, State.STRANDED, energy=0.05)
    helper = at_an_asteroid(model, "hauler", there, State.LISTENING, cargo=4.0)
    helper.enter(State.HOMEWARD)  # with a full hold it was about to leave
    messages = []
    while model.calls["rescue served"] == 0:
        assert model.engine.tick < 1500
        messages += run(model, 1)[0]
    offer = next(decode(m.content) for m in messages if m.performative == Performative.PROPOSE)
    assert offer.cargo == pytest.approx(-4.0) and offer.energy > 0
    assert helper.load == pytest.approx(0.0) and stranded.load == pytest.approx(4.0)
    assert model.environment.cargo(stranded.ship).amount == pytest.approx(4.0)
    assert helper.state != State.LEAVING
    while stranded.state != State.QUEUEING:  # with the energy received it gets to the station
        assert model.engine.tick < 5000
        model.step()


def test_calls_for_help_that_nobody_accepts_grow_apart(model):
    here, there = neighbours(model)
    stranded = at_an_asteroid(model, "miner", here, State.STRANDED, energy=0.01)
    helper = at_an_asteroid(model, "hauler", there, State.LISTENING, energy=0.02)  # it cannot help
    ticks = []
    for _ in range(1500):
        model.step()
        helper.enter(State.LISTENING)
        ticks += [model.engine.tick for m in model.delivered if m.performative == Performative.CFP]
    gaps = np.diff(ticks)
    assert stranded.state == State.STRANDED and len(gaps) >= 3
    assert (np.diff(gaps) >= 0).all() and gaps[0] < 120 and gaps[-1] >= 400


# --- signs on the asteroids -------------------------------------------------------------------


def choices(model, hauler, times=400):
    """Where a hauler would go, if it could reach any asteroid."""
    found = Counter()

    def leave(weight):
        found[int(model.rng.choice(model.environment.asteroids, p=weight / weight.sum()))] += 1
        return True

    hauler._leave_for = leave
    for _ in range(times):
        hauler.choose_zone()
    return found


def test_a_waiting_hauler_leaves_a_mark_that_those_in_range_read(model):
    here, there = neighbours(model)
    waiting = at_an_asteroid(model, "hauler", here, State.LISTENING)
    other = at_an_asteroid(model, "hauler", there, State.LISTENING)
    assert model.environment.marks == {here: 0, there: 0}
    run(model, 11)
    assert other.marks[here] == 0 and waiting.marks[there] == 0
    run(model, 200)
    assert model.environment.marks[here] > 100, "the mark is not renewed"


def test_marks_reach_far_ships_with_the_reports(model):
    here, _ = neighbours(model)
    hauler = at_an_asteroid(model, "hauler", here, State.LISTENING)
    name, far = model.engine.scenario.bodies[here].name, int(model.environment.asteroids[-1])
    for tick in (50, 20):  # older news does not cancel the latest
        hauler.hear(SiteReport((), (Mark(model.engine.scenario.bodies[far].name, tick), Mark("nowhere", 9))))
    assert hauler.marks == {here: 0, far: 50}
    heard = []
    hauler.in_range = lambda *hulls: ["hauler-9"]
    hauler.send = lambda performative, receivers, content: heard.append(content)
    hauler._report()
    assert heard == [SiteReport((), (Mark(model.engine.scenario.bodies[far].name, 50), Mark(name, 0)))]


def test_a_mark_keeps_the_others_away_until_it_evaporates(model):
    here, there = neighbours(model)
    hauler = at_an_asteroid(model, "hauler", there, State.LISTENING)
    hauler.expect_cargo(here, 2.0, 0)
    free = choices(model, hauler)[here]
    hauler.learn_mark(here, 0)
    marked = choices(model, hauler)[here]
    hauler.marks[here] = -10 * int(hauler.behaviour.news.mark_lifetime)
    evaporated = choices(model, hauler)[here]
    assert marked < 0.1 * free and evaporated > 0.9 * free


def test_a_hauler_follows_strong_signs_more_often_than_weak_ones(model):
    here, there = neighbours(model)
    hauler = at_an_asteroid(model, "hauler", there, State.LISTENING)
    hauler.threshold = 0.5
    followed = []
    for amount in (0.2, 1.0, 2.0):
        hauler.waiting[here] = (amount, 0)
        followed.append(choices(model, hauler)[here] / 400)
    weak, middle, strong = followed
    assert weak < 0.3 < middle < 0.7 < strong


def test_without_marks_and_doubts_haulers_always_follow_the_news(monkeypatch):
    monkeypatch.setattr("hive_orbit.simulation.model.load_scenario", lambda *a: replace(load_scenario(*a), ships=()))
    model = HiveOrbit(settings=load_settings("base", {
        "behaviour.news.marks": False, "behaviour.hauler.follow_threshold": [0.001, 0.001]}))
    here, there = neighbours(model)
    hauler = at_an_asteroid(model, "hauler", there, State.LISTENING)
    run(model, 200)
    assert not model.environment.marks and not hauler.marks
    hauler.waiting[here] = (1.0, model.engine.tick)
    assert choices(model, hauler) == {here: 400}


def test_a_long_queue_holds_back_new_ships(model):
    station = the_station(model)
    before = station.production.responses()
    station.terminals.crowd = 10.0
    after = station.production.responses()
    assert after["collector"] == before["collector"] > 0
    assert after["miner"] < before["miner"] / 10 and after["hauler"] < before["hauler"] / 10


def test_nothing_is_built_once_the_ring_is_complete(model):
    model.engine.ring.slots[:] = 0
    assert not any(the_station(model).production.responses().values())


def test_the_energy_for_a_collector_comes_before_the_recharges(model):
    env, station = model.environment, the_station(model)
    warehouse = station.warehouse
    docked = model.engine.build(station.body, "hauler", energy=1.0)
    warehouse.energy, station.production.goal = 1.0, "collector"
    model.engine.world.tick = model.settings.behaviour.station.first_build
    station.production.step()
    env.recharge(docked)
    assert model.engine.ships.energy[docked] == 1.0 and warehouse.energy == 1.0
    warehouse.stock[:] = 0.0  # without the materials there is nothing to save for
    station.production.step()
    env.recharge(docked)
    assert model.engine.ships.energy[docked] > 1.0


def test_without_energy_a_station_only_thinks_of_collectors(model):
    station = the_station(model)
    station.production.stimuli = {"miner": 1.0, "hauler": 1.0}
    station.warehouse.energy = 22.0  # with the reserve, a miner takes 20 and a hauler 26
    response = station.production.responses()
    assert response["miner"] > 0 and response["hauler"] == 0 and response["collector"] > 0
    station.warehouse.energy = 0.0
    assert [k for k, r in station.production.responses().items() if r > 0] == ["collector"]


@pytest.mark.parametrize("goal", ["miner", "hauler", "upgrade", "founder"])
def test_a_goal_is_dropped_when_its_energy_goes_elsewhere(model, goal):
    station = the_station(model)
    production, warehouse = station.production, station.warehouse
    model.engine.world.tick = model.settings.behaviour.station.first_build
    production.goal, production.goal_since = goal, station.tick
    warehouse.stock[:] = 0.0
    production.step()
    assert production.goal == goal  # the materials can still arrive
    warehouse.energy = 5.0
    production.step()
    assert production.goal == "collector"
    warehouse.stock[:] = 50.0
    production.step()
    assert [w.what for w in production.works.values()] == ["collector"]


def test_a_miner_leaves_the_terminal_even_if_all_known_sites_are_taken(model):
    ship = model.engine.build(the_station(model).body, "miner")
    model.add_ship(ship)
    miner = model.ships[ship]
    miner.enter(State.DOCKED)
    names = {a: model.engine.scenario.bodies[a].name for a in model.environment.asteroids.tolist()}
    taken = max(names, key=lambda a: model.environment._initial[a])
    miner.sites = {a: Site(n, 1.0 if a == taken else 0.01, 1.0, 0.0, 0) for a, n in names.items()}
    while model.engine.sites(taken) > sum(model.engine.ships.body == taken):
        model.engine.add_parked_ship("miner", taken)
    for _ in range(100):
        model.step()
    assert miner.state not in (State.DOCKED, State.DOCKING)


def test_poor_sites_are_worth_it_when_the_rich_ones_run_out(model):
    miner = at_an_asteroid(model, "miner", neighbours(model)[0], State.DIGGING)
    miner._compare_sites()
    before = miner.poor
    miner.sites = {a: Site(model.engine.scenario.bodies[a].name, 0.1, 1.0, 0.0, 0) for a in
                   model.environment.asteroids.tolist()}
    miner._compare_sites()
    assert miner.poor == pytest.approx(0.045) and before > 2 * miner.poor


def test_the_station_serves_the_urgent_first():
    station = the_station(HiveOrbit())

    def request(energy, cargo, waited, ship=5):
        return Request(message(), ship, Dock(station.name, Cargo(cargo, 0.0), energy), station.tick - waited)

    hull = station.engine.scenario.hulls[station.engine.ships.hull[5]]
    urgent, full, empty = request(0.1, 0.0, 0), request(3.0, hull.capacity, 0), request(3.0, 0.0, 0)
    patient = request(3.0, 0.0, 600)
    assert sorted((empty, patient, full, urgent), key=station.terminals.priority) == [empty, full, patient, urgent]


# --- the whole ------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def story():
    """A simulation long enough for the first collectors, with its messages and its events."""
    model = HiveOrbit("base", 1)
    return model, *run(model, 3000)


def test_the_ring_grows_without_losses(story):
    model, _, events = story
    kinds = Counter(e.kind for e in events)
    assert kinds["opened"] >= 2 and kinds["transfer"] >= 5
    assert not kinds["impact"] and not kinds["left_world"]
    assert model.engine.harvested > 0 and the_station(model).warehouse.delivered.sum() > 10


def test_no_material_appears_or_disappears(story):
    model, _, _ = story
    env, warehouse = model.environment, the_station(model).warehouse
    dug = sum(env._initial.values()) - sum(env._left.values())
    on_board = sum(env.cargo(i).amount for i in model.ships)
    assert dug == pytest.approx(on_board + warehouse.delivered.sum())
    for i in model.ships:
        assert env.cargo(i).amount == pytest.approx(model.engine.cargo(i), abs=1e-6)
    assert (warehouse.stock >= 0).all() and warehouse.energy >= 0


def test_all_messages_are_understood(story):
    _, messages, _ = story
    said = Counter(m.performative for m in messages)
    assert not said[Performative.NOT_UNDERSTOOD]
    assert all(said[p] for p in (Performative.CFP, Performative.PROPOSE, Performative.REFUSE, Performative.ACCEPT_PROPOSAL,
                                 Performative.REQUEST, Performative.AGREE, Performative.INFORM))
    json.dumps([m.to_dict() for m in messages], allow_nan=False)


def test_the_same_seed_gives_the_same_simulation():
    def fingerprint(seed):
        model = HiveOrbit("base", seed)
        messages, _ = run(model, 600)
        return [m.to_dict() for m in messages], model.engine.ships.pos.tolist()

    first = fingerprint(3)
    assert first == fingerprint(3) != fingerprint(4)


def test_without_transport_the_miners_carry_their_own_cargo():
    model = HiveOrbit("base", 1, settings=load_settings("base", {"behaviour.contracts.transport": False}))
    here, _ = neighbours(model)
    miner = at_an_asteroid(model, "miner", here, State.DIGGING, cargo=2.0)
    messages, _ = run(model, 60)
    assert not any(m.performative == Performative.CFP for m in messages)
    assert miner.state in (State.LEAVING, State.HOMEWARD)


def test_a_hold_is_emptied_whatever_the_stock_in_the_scenario():
    model = HiveOrbit("planetary")  # its stock is made of whole numbers
    ship = model.engine.build(the_station(model).body, "hauler")
    model.engine.ships.mass[ship] += 1.0
    model.environment._add(ship, np.array([0.25, 0.75]))
    stock = the_station(model).warehouse.stock
    before = stock.copy()
    while model.environment.unload(ship):
        pass
    assert stock - before == pytest.approx([0.25, 0.75])


def test_a_docked_ship_unloads_and_recharges_at_the_same_time(model):
    ship = model.engine.build(the_station(model).body, "hauler")
    model.add_ship(ship)
    agent, s = model.ships[ship], model.engine.ships
    s.energy[ship] = 1.0
    s.mass[ship] += 1.0
    model.environment._add(ship, np.array([0.5, 0.5]))
    agent.enter(State.DOCKED)
    cargo, energy = agent.load, agent.energy
    model.step()
    assert agent.load < cargo and agent.energy > energy
    while agent.state == State.DOCKED:
        assert model.engine.tick < 500
        model.step()
    assert agent.load == pytest.approx(0.0)  # it never leaves with something still on board


def test_the_file_of_a_scenario_can_change_the_rules():
    assert load_settings("planetary").asteroids.count > load_settings("base").asteroids.count
    assert load_settings("planetary", {"mining.dig_rate": 1}).mining.dig_rate == 1.0
