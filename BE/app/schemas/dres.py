from pydantic import BaseModel


class DresLoginData(BaseModel):
    username: str
    password: str