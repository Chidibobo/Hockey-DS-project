from typing import Final, Tuple

X_MIN_HALF: Final[float] = 0
X_MAX_HALF: Final[float] = 100
Y_MIN: Final[float] = -42.5
Y_MAX: Final[float] = 42.5

RINK_WIDTH_FT: Final[float] = X_MAX_HALF - X_MIN_HALF
RINK_HEIGHT_FT: Final[float] = Y_MAX - Y_MIN

SEASONS: Final[Tuple[str, ...]] = (
    "2016-2017", "2017-2018", "2018-2019", "2019-2020", "2020-2021", "2021-2022", "2022-2023", "2023-2024"
)

__all__ = [
    "X_MIN_HALF", "X_MAX_HALF", "Y_MIN", "Y_MAX",
    "RINK_WIDTH_FT", "RINK_HEIGHT_FT",
    "SEASONS"
]