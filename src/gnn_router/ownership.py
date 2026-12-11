"""Verify local port claims against retained Connector CIR ownership exports."""

from __future__ import annotations

from .data import canonical, digest, require, valid_digest

ROLES = ("actions", "observations", "preferences")


def index_projections(projections):
    """Check graph identity, unique agents and unambiguous action ownership."""
    require(isinstance(projections, dict), "cir_ownership must be keyed by graph_id")
    graphs = {}
    for graph_id, projection in projections.items():
        require(
            valid_digest(graph_id)
            and isinstance(projection, dict)
            and projection.get("graph_id") == graph_id,
            "CIR projection graph_id mismatch",
        )
        rows = projection.get("agents")
        require(isinstance(rows, list), "CIR ownership projection needs agents")
        agents = {}
        action_owners = set()
        for row in rows:
            require(isinstance(row, dict), "invalid CIR agent row")
            agent = row.get("node_id")
            require(
                isinstance(agent, str) and agent and agent not in agents,
                "missing or duplicate CIR agent node_id",
            )
            for role in ROLES:
                slots = row.get(role)
                require(
                    isinstance(slots, list)
                    and all(isinstance(x, str) and x for x in slots)
                    and len(slots) == len(set(slots)),
                    f"invalid CIR {role} for {agent}",
                )
            require(
                action_owners.isdisjoint(row["actions"]),
                "CIR action has multiple owners",
            )
            action_owners.update(row["actions"])
            agents[agent] = row
        graphs[graph_id] = (agents, digest(canonical(projection)))
    return graphs


def bind_agent(graphs, binding):
    require(isinstance(binding, dict), "cir_agent must specify graph_id and node_id")
    graph_id = binding.get("graph_id")
    node_id = binding.get("node_id")
    require(
        isinstance(graph_id, str) and graph_id in graphs,
        "unknown CIR ownership graph_id",
    )
    agents, projection_hash = graphs[graph_id]
    require(
        isinstance(node_id, str) and node_id in agents,
        f"unknown CIR agent node {node_id}",
    )
    receipt = {
        "graph_id": graph_id,
        "agent_node_id": node_id,
        "ownership_sha256": projection_hash,
        "ports": {},
    }
    return agents[node_id], receipt


def bind_slot(agent, binding):
    require(
        agent is not None and isinstance(binding, dict),
        "cir_slot needs an explicit CIR agent binding",
    )
    role = binding.get("role")
    node = binding.get("node_id")
    require(role in ROLES, f"unknown CIR slot role {role}")
    require(
        isinstance(node, str) and node in agent[role],
        f"CIR agent {agent['node_id']} does not own {role} node {node}",
    )
    return {"role": role, "node_id": node}
