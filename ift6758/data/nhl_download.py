from __future__ import annotations

import os              
import time            
import json            
import pathlib         
from dataclasses import dataclass  
from typing import Dict, Any, List, Optional, Iterable  

import requests        
from requests.adapters import HTTPAdapter              
from urllib3.util.retry import Retry                   
from tqdm import tqdm  


# Config
# default cache root; 
DEFAULT_CACHE_DIR = pathlib.Path(os.getenv("NHL_DATA_DIR", "data_cache"))

# OLD API 
OLD_SCHEDULE_URL = "https://statsapi.web.nhl.com/api/v1/schedule"
OLD_FEED_URL     = "https://statsapi.web.nhl.com/api/v1/game/{game_id}/feed/live"

# NEW API (resolves as api-web.nhle.com)
NEW_CLUB_SCHEDULE_SEASON = "https://api-web.nhle.com/v1/club-schedule-season/{team}/{season}"  
NEW_PLAY_BY_PLAY         = "https://api-web.nhle.com/v1/gamecenter/{game_id}/play-by-play"      

# 32 current team codes for club-schedule-season (3–letter codes per docs)
TEAM_CODES: List[str] = [
    "ANA","ARI","BOS","BUF","CGY","CAR","CHI","COL","CBJ","DAL","DET","EDM",
    "FLA","LAK","MIN","MTL","NSH","NJD","NYI","NYR","OTT","PHI","PIT","SJS",
    "SEA","STL","TBL","TOR","VAN","VGK","WPG","WSH"
]

# Utility: functional “load or download” 

def load_or_download_game(game_id, out_path: pathlib.Path, session: requests.Session, url_template, sleep: float = 0.25):
    """Load JSON if cached, else download from url_template.format(game_id=...), cache, return."""
    # use cache if file exists already
    if out_path.exists():
        return json.loads(out_path.read_text())
    # otherwise download and cache
    url = url_template.format(game_id=game_id)
    r = session.get(url, timeout=60)
    r.raise_for_status()
    data = r.json()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(data, indent=2))
    time.sleep(sleep)  
    return data

# Downloader class 
@dataclass
class NHLDownloader:
    """
    Download NHL play-by-play.
    - By default uses we use the new API (api-web.nhle.com).
    - We can still force the old API with `use_new_api=False` if needed.

    Cache layout:
      <cache_dir>/<season_str>/<game_id>.json
      where season_str is like '20162017'.

      - New API schedule is per-team; we loop all 32 teams and de-duplicate game IDs. :contentReference[oaicite:2]{index=2}
      - New API PBP endpoint: /v1/gamecenter/{game_id}/play-by-play. :contentReference[oaicite:3]{index=3}
    """
    cache_dir: pathlib.Path = DEFAULT_CACHE_DIR  
    sleep: float = 0.25                          
    session: Optional[requests.Session] = None   
    use_new_api: bool = True                     

    def __post_init__(self) -> None:
        # ensure cache exists
        self.cache_dir = pathlib.Path(self.cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        if self.session is None:
            retries = Retry(
                total=5,
                backoff_factor=0.6,
                status_forcelist=[429, 500, 502, 503, 504],
                allowed_methods=["GET"],
                raise_on_status=False,
            )
            s = requests.Session()
            s.trust_env = False  
            s.headers.update({"User-Agent": "IFT6758-m1/1.0"})
            adapter = HTTPAdapter(max_retries=retries)
            s.mount("https://", adapter); s.mount("http://", adapter)
            self.session = s

    # helpers
    def season_str(self, start_year):
        """Return the canonical season string for a start year.

        Parameters
        ----------
        start_year : int
            Season start year (e.g., 2016).

        Returns
        -------
        str
            Concatenated season string, e.g., ``"20162017"``.
        """
        return f"{start_year}{start_year + 1}"

    def season_dir(self, start_year):
        """Ensure and return the cache subdirectory for a season.

        Parameters
        ----------
        start_year : int
            Season start year.

        Returns
        -------
        pathlib.Path
            Directory path ``<cache>/<YYYYYYYY>``.
        """

        d = self.cache_dir / self.season_str(start_year)
        d.mkdir(parents=True, exist_ok=True)
        return d

    def game_path(self, start_year, game_id):
        """Return the cache file path for a specific game.

        Parameters
        ----------
        start_year : int
            Season start year.
        game_id : int or str
            NHL game identifier.

        Returns
        -------
        pathlib.Path
            File path ``<cache>/<YYYYYYYY>/<game_id>.json``.
        """

        return self.season_dir(start_year) / f"{game_id}.json"

    # discover games for a season 
    def list_games_for_season(self, start_year, include_regular = True, include_playoffs = True):
        """List game metadata dicts for a given season.

        Uses the new per-club schedule when ``use_new_api=True`` by iterating
        all team codes and de-duplicating game IDs. Falls back to the legacy
        schedule endpoint otherwise.

        Parameters
        ----------
        start_year : int
            Season start year (e.g., 2016).
        include_regular : bool, optional
            Include regular season games, by default True.
        include_playoffs : bool, optional
            Include playoff games, by default True.

        Returns
        -------
        list of dict
            Each dict includes at least ``gamePk`` (int) and ``season`` (str).
            When available, ``gameType`` may be present (e.g., "R" or "P").

        Raises
        ------
        requests.HTTPError
            If an HTTP call fails with an error status.
        """
        """
        Return dicts with keys: gamePk (int), season (str), and gameType (if available).
        - NEW API path: loop TEAM_CODES with /v1/club-schedule-season/{team}/{season} and collect `id` as gameId. :contentReference[oaicite:4]{index=4}
        """
        season = self.season_str(start_year)
        out: List[Dict[str, Any]] = []

        if self.use_new_api:
            seen = set()  # de-duplicate across teams
            for team in TEAM_CODES:
                url = NEW_CLUB_SCHEDULE_SEASON.format(team=team, season=season)
                resp = self.session.get(url, timeout=60)
                resp.raise_for_status()
                data = resp.json()
                # new API payload has a 'games' list; each entry includes 'id' (gameId like 2023020204)
                for g in data.get("games", []):
                    gid = g.get("id")
                    if not isinstance(gid, int):
                        continue
                    # filter by type if needed (new API exposes 'gameType' as string code sometimes)
                    if gid not in seen:
                        seen.add(gid)
                        out.append({"gamePk": gid, "season": season, "gameType": g.get("gameType")})
            # optionally filter regular/playoffs if gameType present
            if include_regular is False or include_playoffs is False:
                tmp = []
                for g in out:
                    gt = g.get("gameType")
                    if gt is None:
                        tmp.append(g)  # keep if unknown
                    else:
                        keep = (gt == "R" and include_regular) or (gt == "P" and include_playoffs)
                        if keep:
                            tmp.append(g)
                out = tmp
            return out

        #  OLD API fallback 
        params = {"season": season}
        sched = self.session.get(OLD_SCHEDULE_URL, params=params, timeout=60)
        sched.raise_for_status()
        js = sched.json()
        for day in js.get("dates", []):
            for g in day.get("games", []):
                gt = g.get("gameType")  # 'R' or 'P', etc.
                if (gt == "R" and include_regular) or (gt == "P" and include_playoffs):
                    out.append({"gamePk": g["gamePk"], "season": season, "gameType": gt})
        return out

    # fetch one game 
    def fetch_game(self, start_year, game_id, overwrite = False) -> pathlib.Path:
        """Download and cache a single game's play-by-play JSON.

        If the file already exists and ``overwrite`` is False, the cache is reused.

        Parameters
        ----------
        start_year : int
            Season start year.
        game_id : int
            NHL game identifier (e.g., 2023020204).
        overwrite : bool, optional
            Overwrite existing cache file, by default False.

        Returns
        -------
        pathlib.Path
            Path to the cached JSON file.

        Raises
        ------
        requests.HTTPError
            If the API request fails.
        """
        out_path = self.game_path(start_year, game_id)
        if out_path.exists() and not overwrite:
            return out_path

        if self.use_new_api:
            data = self.session.get(NEW_PLAY_BY_PLAY.format(game_id=game_id), timeout=60).json()
        else:
            data = self.session.get(OLD_FEED_URL.format(game_id=game_id), timeout=60).json()

        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(data, indent=2))
        time.sleep(self.sleep)
        return out_path

    # fetch whole season 
    def fetch_season(self, start_year, include_regular = True, include_playoffs = True, overwrite = False):
        """Download and cache all games for a season.

        Parameters
        ----------
        start_year : int
            Season start year.
        include_regular : bool, optional
            Include regular season games, by default True.
        include_playoffs : bool, optional
            Include playoff games, by default True.
        overwrite : bool, optional
            Overwrite existing cached files, by default False.

        Returns
        -------
        list[pathlib.Path]
            Paths to all cached game JSON files for the season.
        """

        games = self.list_games_for_season(start_year, include_regular, include_playoffs)
        paths: List[pathlib.Path] = []
        for g in tqdm(games, desc=f"Season {self.season_str(start_year)}"):
            paths.append(self.fetch_game(start_year, g["gamePk"], overwrite=overwrite))
        return paths

    #  fetch range of seasons 
    def fetch_range(self, start_year_start, start_year_end_inclusive, include_regular = True, include_playoffs = True, overwrite = False):
        """Download and cache games for a range of seasons (inclusive).

        Parameters
        ----------
        start_year_start : int
            First season start year (inclusive).
        start_year_end_inclusive : int
            Last season start year (inclusive).
        include_regular : bool, optional
            Include regular season games, by default True.
        include_playoffs : bool, optional
            Include playoff games, by default True.
        overwrite : bool, optional
            Overwrite existing cache files, by default False.
        """

        for y in range(start_year_start, start_year_end_inclusive + 1):
            self.fetch_season(y, include_regular, include_playoffs, overwrite=overwrite)

    # (optional) construct legacy GAME_ID format 
    @staticmethod
    def construct_game_id(start_year: int, game_type_code: int, seq_num: int) -> int:
        """Construct a legacy-style game ID (YYYYTTNNNN).

        Parameters
        ----------
        start_year : int
            Season start year (YYYY).
        game_type_code : int
            Game type code as two digits (e.g., 02 = regular, 03 = playoffs in legacy formats).
        seq_num : int
            Zero-padded sequence number within the type.

        Returns
        -------
        int
            Integer-encoded legacy game ID, e.g., ``2017020001``.
        """
        # legacy formatting YYYY + TT + NNNN (e.g., 2017020001)
        return int(f"{start_year}{game_type_code:02d}{seq_num:04d}")

# Convenience for Milestone 1
def fetch_m1_range(cache_dir: str | pathlib.Path = DEFAULT_CACHE_DIR, overwrite = False, use_new_api = True):
    """Fetch a standard range of seasons for IFT6758 Milestone 1.

    Downloads 2016–17 through 2023–24 (regular season + playoffs) using the chosen API.

    Parameters
    ----------
    cache_dir : str or pathlib.Path, optional
        Root cache directory, by default ``DEFAULT_CACHE_DIR``.
    overwrite : bool, optional
        Overwrite any existing cached files, by default False.
    use_new_api : bool, optional
        Use the new NHL API (True) or the legacy API (False), by default True.

    Returns
    -------
    None
        This function orchestrates downloads and does not return data.
    """
    """Fetch 2016–17 … 2023–24 (reg + playoffs). Defaults to new API."""

    dl = NHLDownloader(cache_dir=cache_dir, use_new_api=use_new_api)
    dl.fetch_range(2016, 2023, include_regular=True, include_playoffs=True, overwrite=overwrite)


