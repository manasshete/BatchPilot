"""Workspace setup and reusable planning presets."""
from dataclasses import dataclass
from typing import Literal
from collections.abc import Mapping

from pydantic import BaseModel, ConfigDict, Field, model_validator

PRESETS = {
    "bakery": {"resources": ["Oven 1", "Oven 2"], "jobs": ["Cake", "Cookies", "Cupcakes"], "minutes": [50, 35, 30]},
    "kirana": {"resources": ["Packing station 1", "Packing station 2"], "jobs": ["Grocery order", "Bulk order", "Restock task"], "minutes": [15, 30, 25]},
    "clinic": {"resources": ["Operations room 1", "Operations room 2"], "jobs": ["Room preparation", "Supply check", "Equipment setup"], "minutes": [20, 20, 30]},
    "custom": {"resources": ["", ""], "jobs": [""], "minutes": [30]},
}

TEMPLATE_NAMES = {
    "bakery": "Bakery", "kirana": "Kirana store", "clinic": "Clinic operations", "custom": "Start from scratch",
}


class JobType(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=48)
    minutes: int = Field(ge=5, le=240)
    capacity: int = Field(default=1, ge=1, le=108)


class WorkspaceSetup(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=2, max_length=64)
    industry: Literal["bakery", "kirana", "clinic", "custom"]
    opens: int = Field(ge=0, le=1438)
    closes: int = Field(ge=1, le=1439)
    resources: list[str] = Field(min_length=1, max_length=6)
    jobs: list[JobType] = Field(min_length=1, max_length=8)

    @model_validator(mode="after")
    def validate_schedule(self):
        self.resources = [resource.strip() for resource in self.resources]
        if any(not resource or len(resource) > 48 for resource in self.resources):
            raise ValueError("Resource names must have 1 to 48 characters.")
        if len({name.casefold() for name in self.resources}) != len(self.resources):
            raise ValueError("Use a different name for each resource.")
        if len({job.name.casefold() for job in self.jobs}) != len(self.jobs):
            raise ValueError("Use a different name for each job type.")
        if self.closes <= self.opens or any(job.minutes > self.closes - self.opens for job in self.jobs):
            raise ValueError("The working window must fit each job type.")
        return self


@dataclass(frozen=True)
class PlanningConfig:
    opens: int
    closes: int
    resources: tuple[str, ...]
    recipes: Mapping[str, tuple[int, int, int]]
    capacities: Mapping[str, int]

