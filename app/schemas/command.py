from pydantic import BaseModel, Field


class CommandRequest(BaseModel):
    """自然语言命令请求体。"""

    text: str = Field(
        min_length=1, max_length=500, description="自然语言指令，如「把客厅空调开到 26 度」"
    )
