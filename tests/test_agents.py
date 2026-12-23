"""The agents and what they say to each other."""
import json
from collections import Counter
from dataclasses import replace

import numpy as np
import pytest

from agents import HiveOrbit
from agents.acl import Message, Performative, Protocol
from agents.network import Network
from agents.ontology import (
    Because, Cargo, Dock, InvalidContent, Need, Offer, PickUp, Reason, Rescue, Site, SiteReport, Terminal, decode,
)
from agents.rules import load_rules
from agents.ship import State
from agents.station import Request
from physics import load_scenario

CARGO = Cargo(0.5, 1.0)
CONTENTS = [
    CARGO, Need(0.2, 0.9, 50), SiteReport((Site("AST-001", 0.7, 0.9, 1.5, 40), Site("AST-002", 0.1, 1.0, 0.0, 7))),
    PickUp("AST-001", CARGO, 0.004, 2.5), Rescue("hauler-3", (1.0, 2.0), (0.1, -0.2), CARGO, 0.1),
    Dock("MegaStation", CARGO, 3.0), Terminal(1), Offer(340, 1.5, 2.0), Because(Reason.BUSY),
]


def message(sender="miner-1", receivers=("hauler-2",), performative=Performative.INFORM, content=None, **more):
    content = Because(Reason.BUSY).encode() if content is None else content
    return Message(performative, sender, receivers, content, conversation_id="c", reply_with="r", **more)


@pytest.fixture
def model(monkeypatch):
    """A world with nobody but the station: each test adds the ships it needs."""
    monkeypatch.setattr("agents.model.load_scenario", lambda *a: replace(load_scenario(*a), ships=()))
    return HiveOrbit()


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
    {"predicate": "site-report", "sites": [{"concept": "terminal", "number": 1}]},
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


def test_the_station_serves_the_urgent_first():
    station = HiveOrbit().station

    def request(energy, cargo, waited, ship=5):
        return Request(message(), ship, Dock(station.body_name, Cargo(cargo, 0.0), energy), station.tick - waited)

    hull = station.engine.scenario.hulls[station.engine.ships.hull[5]]
    urgent, full, empty = request(0.1, 0.0, 0), request(3.0, hull.capacity, 0), request(3.0, 0.0, 0)
    patient = request(3.0, 0.0, 600)
    assert sorted((empty, patient, full, urgent), key=station.priority) == [empty, full, patient, urgent]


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
    assert model.engine.harvested > 0 and model.environment.delivered.sum() > 10


def test_no_material_appears_or_disappears(story):
    model, _, _ = story
    env = model.environment
    dug = sum(env._initial.values()) - sum(env._left.values())
    on_board = sum(env.cargo(i).amount for i in model.ships)
    assert dug == pytest.approx(on_board + env.delivered.sum())
    for i in model.ships:
        assert env.cargo(i).amount == pytest.approx(model.engine.cargo(i), abs=1e-6)
    assert (env.stock >= 0).all() and env.energy >= 0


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
    model = HiveOrbit("base", 1, rules=load_rules("base", transport=False))
    here, _ = neighbours(model)
    miner = at_an_asteroid(model, "miner", here, State.DIGGING, cargo=2.0)
    messages, _ = run(model, 60)
    assert not any(m.performative == Performative.CFP for m in messages)
    assert miner.state in (State.LEAVING, State.HOMEWARD)


def test_a_hold_is_emptied_whatever_the_stock_in_the_scenario():
    model = HiveOrbit("planetary")  # its stock is made of whole numbers
    ship = model.engine.build(model.station.body, "hauler")
    model.engine.ships.mass[ship] += 1.0
    model.environment._add(ship, np.array([0.25, 0.75]))
    before = model.environment.stock.copy()
    while model.environment.unload(ship):
        pass
    assert model.environment.stock - before == pytest.approx([0.25, 0.75])


def test_a_docked_ship_unloads_and_recharges_at_the_same_time(model):
    ship = model.engine.build(model.station.body, "hauler")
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
    assert load_rules("planetary").stock["energy"] > load_rules("base").stock["energy"]
    assert load_rules("planetary", dig_rate=1.0).dig_rate == 1.0
