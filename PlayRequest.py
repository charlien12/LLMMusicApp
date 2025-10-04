from pydantic import BaseModel
class PlayRequest(BaseModel):
    prompt: str
    prefer: str = "youtube"
    
class SearchResult(BaseModel):
    title: str
    link: str
    duration: str | None = None
    channel: str | None = None