// The parameters of the advanced tab of the setup page, by subject. Their names are in `parameters` of the languages.
// The others have a place of their own: see `tabOf` in setup.ts.

export type Group = "world" | "agents"; // the rules of the world, or how the agents behave in it

/** Parameters one under the other, or in a table where each row has the same ones. */
export type Section =
  | { id: string; paths: string[] }
  | { id: string; columns: string[]; rows: Record<string, (string | null)[]> };

export interface Category { id: string; group: Group; sections: Section[] }

export const CATALOG: Category[] = [
  {
    id: "ships", group: "world", sections: [
      {
        id: "hulls", columns: ["emptyMass", "hold", "thrust", "battery"], rows: {
          miner: ["ships.miner.empty_mass", "ships.miner.capacity", "ships.miner.thrust", "ships.miner.energy_capacity"],
          hauler: ["ships.hauler.empty_mass", "ships.hauler.capacity", "ships.hauler.thrust", "ships.hauler.energy_capacity"],
          collector: ["ships.collector.empty_mass", null, "ships.collector.thrust", "ships.collector.energy_capacity"],
          founder: ["ships.founder.empty_mass", null, "ships.founder.thrust", "ships.founder.energy_capacity"],
        },
      },
      {
        id: "drilling", paths: [
          "mining.dig_rate", "mining.dig_cost", "ships.gear_ticks",
        ],
      },
      {
        id: "flight", paths: [
          "ships.energy_per_impulse", "ships.transfer_efficiency", "ships.communication_radius", "ships.fault_rate",
        ],
      },
    ],
  },
  {
    id: "stations", group: "world", sections: [
      {
        id: "costs", columns: ["metal", "silicate", "energy"], rows: {
          collector: ["stations.costs.collector.metal", "stations.costs.collector.silicate", "stations.costs.collector.energy"],
          miner: ["stations.costs.miner.metal", "stations.costs.miner.silicate", "stations.costs.miner.energy"],
          hauler: ["stations.costs.hauler.metal", "stations.costs.hauler.silicate", "stations.costs.hauler.energy"],
          founder: ["stations.costs.founder.metal", "stations.costs.founder.silicate", "stations.costs.founder.energy"],
          level_2: ["stations.upgrades.level_2.metal", "stations.upgrades.level_2.silicate", "stations.upgrades.level_2.energy"],
          level_3: ["stations.upgrades.level_3.metal", "stations.upgrades.level_3.silicate", "stations.upgrades.level_3.energy"],
        },
      },
      {
        id: "harbor", paths: [
          "stations.unload_rate", "stations.recharge_rate", "stations.build_time", "stations.collector_charge",
        ],
      },
      {
        id: "growth", paths: [
          "stations.yields", "stations.upgrade_time", "stations.refit_time", "stations.founding_energy", "stations.founding_collectors",
          "stations.unfolding",
        ],
      },
    ],
  },
  {
    id: "ring", group: "world", sections: [
      {
        id: "energy", paths: [
          "ring.shared", "ring.collector_power", "ring.isolated_yield", "ring.opening_ticks",
        ],
      },
    ],
  },
  {
    id: "news", group: "agents", sections: [
      {
        id: "news", paths: [
          "behaviour.news.lifetime", "behaviour.news.waiting_lifetime", "behaviour.news.waiting_expiry", "behaviour.news.queue_lifetime",
          "behaviour.news.beacons", "behaviour.news.beacon_interval", "behaviour.news.reports", "behaviour.news.report_interval",
          "behaviour.news.report_sites", "behaviour.news.marks", "behaviour.news.mark_lifetime",
        ],
      },
      {
        id: "contracts", paths: [
          "behaviour.contracts.transport", "behaviour.contracts.call_deadline", "behaviour.contracts.proposal_life",
          "behaviour.contracts.margin", "behaviour.contracts.spare", "behaviour.contracts.rescue_interval",
          "behaviour.contracts.longest_rescue_interval",
        ],
      },
    ],
  },
  {
    id: "trips", group: "agents", sections: [
      {
        id: "choice", paths: [
          "behaviour.trips.near", "behaviour.trips.candidates", "behaviour.trips.retry", "behaviour.trips.turn",
        ],
      },
      {
        id: "pace", paths: [
          "behaviour.trips.paces", "behaviour.trips.home_paces", "behaviour.trips.margin", "behaviour.trips.home_margin",
          "behaviour.trips.home_spare",
        ],
      },
    ],
  },
  {
    id: "miners", group: "agents", sections: [
      {
        id: "sites", paths: [
          "behaviour.miner.explore_threshold", "behaviour.miner.exploit_exponent", "behaviour.miner.poor", "behaviour.miner.poorest",
        ],
      },
      {
        id: "battery", paths: [
          "behaviour.miner.call_ahead", "behaviour.miner.call_interval", "behaviour.miner.self_delivery", "behaviour.miner.reserve",
          "behaviour.miner.recharge_below",
        ],
      },
    ],
  },
  {
    id: "haulers", group: "agents", sections: [
      {
        id: "cargo", paths: [
          "behaviour.hauler.follow_threshold", "behaviour.hauler.smallest_pickup", "behaviour.hauler.loading",
          "behaviour.hauler.full_enough", "behaviour.hauler.patience", "behaviour.hauler.patient_load", "behaviour.hauler.long_queue",
          "behaviour.hauler.reserve",
        ],
      },
      {
        id: "rescues", paths: [
          "behaviour.hauler.share_cargo", "behaviour.hauler.ship_value", "behaviour.hauler.rescue_pace",
        ],
      },
    ],
  },
  {
    id: "collectors", group: "agents", sections: [
      {
        id: "collectors", paths: [
          "behaviour.collector.pace", "behaviour.collector.slots_compared", "behaviour.collector.compactness",
        ],
      },
      {
        id: "founders", paths: [
          "behaviour.founder.paces",
        ],
      },
      {
        id: "arcs", paths: [
          "behaviour.arcs.slots", "behaviour.arcs.deadline",
        ],
      },
    ],
  },
  {
    id: "docking", group: "agents", sections: [
      {
        id: "needs", paths: [
          "behaviour.station.stock_target.metal", "behaviour.station.stock_target.silicate", "behaviour.station.need_interval",
        ],
      },
      {
        id: "queue", paths: [
          "behaviour.station.assignment_life", "behaviour.station.urgent_energy", "behaviour.station.waiting_scale",
          "behaviour.station.longest_service", "behaviour.station.enough_charge",
        ],
      },
    ],
  },
  {
    id: "production", group: "agents", sections: [
      {
        id: "goals", paths: [
          "behaviour.station.thresholds.collector", "behaviour.station.thresholds.miner", "behaviour.station.thresholds.hauler",
          "behaviour.station.stimulus_gain", "behaviour.station.stimulus_drop", "behaviour.station.least_collector_stimulus",
          "behaviour.station.crowd",
        ],
      },
      {
        id: "times", paths: [
          "behaviour.station.energy_reserve", "behaviour.station.energy_short", "behaviour.station.invest",
          "behaviour.station.first_build", "behaviour.station.goal_life",
        ],
      },
    ],
  },
  {
    id: "growth", group: "agents", sections: [
      {
        id: "upgrades", paths: [
          "behaviour.station.thresholds.upgrade", "behaviour.station.upgrade_return", "behaviour.station.upgrade_pause",
          "behaviour.station.upgrade_life",
        ],
      },
      {
        id: "foundings", paths: [
          "behaviour.station.thresholds.founder", "behaviour.station.founding_load", "behaviour.station.founding_queue",
          "behaviour.station.founding_slots", "behaviour.station.founding_pause", "behaviour.station.founding_life",
        ],
      },
    ],
  },
];

/** Every parameter of a section. */
export const pathsOf = (s: Section): string[] => ("paths" in s ? s.paths : Object.values(s.rows).flat().filter((p) => p !== null));
