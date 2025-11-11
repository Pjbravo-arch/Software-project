from pydantic import BaseModel

class TextChunkInput(BaseModel):
    text: str
