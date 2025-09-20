import re
import msgspec

_hex = re.compile(r"^[A-F0-9]{8,32}$")

class UserIn(msgspec.Struct):
    username: str
    email: str
    custom_code: str

    async def validate(self):
        # Asynchronous validation to align with async usage across the project
        if not _hex.match(self.custom_code.upper()):
            raise ValueError("custom_code must be hex A-F0-9 length 8-32")
        return self

class FriendDTO(msgspec.Struct):
    id: int
    username: str

class UserOut(msgspec.Struct):
    id: int
    username: str
    email: str
    custom_code: str

class UserWithFriends(UserOut):
    friends: list[FriendDTO]
