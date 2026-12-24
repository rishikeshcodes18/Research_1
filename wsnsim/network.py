import numpy as np
from pydantic import BaseModel, ConfigDict

from wsnsim.settings import FieldSize, Paper

BASE_STATION = -1
REGION_LOWER_LEFT = (
    (0.2, 0.8),
    (0.0, 0.0),
    (0.0, 0.2),
    (0.8, 0.0),
    (0.4, 0.6),
    (0.2, 0.2),
    (0.2, 0.4),
    (0.6, 0.2),
    (0.4, 0.4),
)
REGION_UPPER_RIGHT = (
    (1.0, 1.0),
    (0.8, 0.2),
    (0.2, 1.0),
    (1.0, 0.8),
    (0.8, 0.8),
    (0.6, 0.4),
    (0.4, 0.8),
    (0.8, 0.6),
    (0.6, 0.6),
)
REGION_TYPE_INDEX = (1, 1, 1, 1, 2, 2, 2, 2, 0)
REGION_PASSES_TO = (4, 5, 6, 7) + (BASE_STATION,) * 5


class Nodes(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True, frozen=True)

    positions: np.ndarray
    region: np.ndarray
    type_index: np.ndarray
    battery: np.ndarray


def place_nodes(paper: Paper, field_size: FieldSize, rng: np.random.Generator) -> Nodes:
    counts = np.array(paper.nodes_per_region) * field_size.node_multiplier
    region = np.repeat(np.arange(len(counts)), counts)
    lower = np.array(REGION_LOWER_LEFT)[region] * field_size.side
    upper = np.array(REGION_UPPER_RIGHT)[region] * field_size.side
    type_index = np.array(REGION_TYPE_INDEX)[region]
    return Nodes(
        positions=rng.uniform(lower, upper),
        region=region,
        type_index=type_index,
        battery=np.array(paper.battery_joules)[type_index],
    )
