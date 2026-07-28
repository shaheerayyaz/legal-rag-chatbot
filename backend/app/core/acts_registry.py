"""
The 7 verified Acts (see data/SOURCES.md for verification details).
`act_name` here is exactly what should appear in citation chips —
don't reformat it downstream, get it right once, here.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ActConfig:
    slug: str
    act_name: str
    filename: str
    topic: str


ACTS: list[ActConfig] = [
    ActConfig(
        slug="contract_act_1872",
        act_name="Contract Act, 1872",
        filename="contract_act_1872.pdf",
        topic="contract",
    ),
    ActConfig(
        slug="consumers_protection_1995",
        act_name="Islamabad Consumers Protection Act, 1995",
        filename="consumers_protection_1995.pdf",
        topic="consumer",
    ),
    ActConfig(
        slug="rent_restriction_2001",
        act_name="Islamabad Rent Restriction Ordinance, 2001",
        filename="rent_restriction_2001.pdf",
        topic="tenancy",
    ),
    ActConfig(
        slug="industrial_relations_2012",
        act_name="Industrial Relations Act, 2012",
        filename="industrial_relations_2012.pdf",
        topic="employment",
    ),
    ActConfig(
        slug="standing_orders_1968",
        act_name="West Pakistan Industrial & Commercial Employment (Standing Orders) Ordinance, 1968",
        filename="standing_orders_1968.pdf",
        topic="employment",
    ),
    ActConfig(
        slug="shops_establishment_1969",
        act_name="West Pakistan Shops & Establishment Ordinance, 1969",
        filename="shops_establishment_1969.pdf",
        topic="employment",
    ),
    ActConfig(
        slug="factories_act_1934",
        act_name="Factories Act, 1934",
        filename="factories_act_1934.pdf",
        topic="employment",
    ),
]


def get_act_by_slug(slug: str) -> ActConfig:
    for act in ACTS:
        if act.slug == slug:
            return act
    raise KeyError(f"No act registered with slug '{slug}'")