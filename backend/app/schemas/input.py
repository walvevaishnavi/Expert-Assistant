from pydantic import BaseModel, ConfigDict


class StrictInput(BaseModel):
    """Reject browser-supplied fields such as owner_id and internal IDs."""

    model_config = ConfigDict(extra="forbid")
