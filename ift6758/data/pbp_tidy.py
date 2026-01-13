from __future__ import annotations

import os              #** read NHL_DATA_DIR if set
import json            #** load cached JSON
import pathlib         #** safe paths
from typing import Dict, Any, Iterable, List, Optional

import pandas as pd    #** tabular output

#** Where raw JSON cache lives (same rule as downloader)
DEFAULT_CACHE_DIR = pathlib.Path(os.getenv("NHL_DATA_DIR", "data_cache"))


def parse_game_file(path: pathlib.Path) -> Dict[str, Any]:
    """Load a cached JSON game file and return its data."""
    return json.loads(path.read_text(encoding="utf-8"))

def parse_season_folder(season_dir: pathlib.Path) -> List[Dict[str, Any]]:
    """Parse all game JSONs in <cache>/<season> into a list of game dicts."""
    games = []
    for f in season_dir.glob("*.json"):
        try:
            games.append(parse_game_file(f))
        except Exception as e:
            print(f"[warn] failed {f.name}: {e}")
    return games

def parse_range_to_games(
    cache_base: pathlib.Path = DEFAULT_CACHE_DIR,
    start_year_start: int = 2016,
    start_year_end_inclusive: int = 2023,
) -> List[Dict[str, Any]]:
    """Parse multiple seasons (inclusive) into a list of game dicts."""
    
    all_games = []
    for y in range(start_year_start, start_year_end_inclusive + 1):
        season = f"{y}{y+1}"
        season_dir = cache_base / season
        
        if not season_dir.exists():
            print(f"[info] skipping {season} (no cache found at {season_dir})")
            continue
        print(f"[info] parsing season {season} …")
        games = parse_season_folder(season_dir)
        all_games.extend(games)
    return all_games

def parse_range_and_convert_to_df(
    cache_base: pathlib.Path = DEFAULT_CACHE_DIR,
    start_year_start: int = 2016,
    start_year_end_inclusive: int = 2023,
    shot_and_goals_only: bool = True
) -> pd.DataFrame:
    """
    End-to-end helper: parse multiple seasons and convert events to one DataFrame.
    """
    games_data = parse_range_to_games(
        cache_base=cache_base,
        start_year_start=start_year_start,
        start_year_end_inclusive=start_year_end_inclusive,
    )
    if not games_data:
        print("[warn] No game data found.")
        return pd.DataFrame()
    return convert_events_to_dataframe(games_data, shot_and_goals_only)


def convert_events_to_dataframe(games_data: List[Dict[str, Any]], shot_and_goals_only: bool=True) -> pd.DataFrame:
    """
    Convert NHL game events into a pandas DataFrame.
    
    Parameters:
    -----------
    games_data : List[Dict[str, Any]]
        List of game dictionaries containing play-by-play data
        
    Returns:
    --------
    pd.DataFrame
        DataFrame containing shot and goal events with relevant features
    """
    events_list = []
    
    for game in games_data:
        game_id = game.get('id')
        game_type = game.get('gameType')
        
        # Get plays and roster
        plays = game.get('plays', [])
        roster_spots = game.get('rosterSpots', [])
        
        # Create a player lookup dictionary for faster access
        player_lookup = {}
        for player in roster_spots:
            player_id = player.get('playerId')
            first_name = player.get('firstName', {}).get('default', '')
            last_name = player.get('lastName', {}).get('default', '')
            full_name = f"{first_name} {last_name}".strip()
            player_lookup[player_id] = full_name
        
        for play in plays:
            event_type = play.get('typeDescKey', '')
            
            
            if event_type in ['shot-on-goal']:
                event_type = 'shot'
                
            if shot_and_goals_only and event_type not in ['shot', 'goal']:
                continue
            
            if event_type in ['missed-shot', 'blocked-shot']:
                continue
            
            # Determine if it's a goal or shot
            is_goal = (event_type == 'goal')
            
            # Extract time and period information
            period_descriptor = play.get('periodDescriptor', {})
            period = period_descriptor.get('number')
            period_type = period_descriptor.get('periodType')
            time_in_period = play.get('timeInPeriod')
            time_remaining = play.get('timeRemaining')
            
            # Extract detailed play information
            details = play.get('details', {})
            
            # Extract team information
            team_id = details.get('eventOwnerTeamId')
            
            # Determine team name from game data
            team_name = None
            if team_id == game.get('homeTeam', {}).get('id'):
                team_name = game.get('homeTeam', {}).get('abbrev')
            elif team_id == game.get('awayTeam', {}).get('id'):
                team_name = game.get('awayTeam', {}).get('abbrev')
            
            # Extract player information
            # Goals use 'scoringPlayerId', shots use 'shootingPlayerId'
            shooter_id = details.get('scoringPlayerId') if is_goal else details.get('shootingPlayerId')
            goalie_id = details.get('goalieInNetId')
            
            # Get player names from lookup dictionary
            shooter_name = player_lookup.get(shooter_id)
            goalie_name = player_lookup.get(goalie_id)
            
            # Extract shot details
            shot_type = details.get('shotType')
            
            # Extract coordinates
            x_coord = details.get('xCoord')
            y_coord = details.get('yCoord')
            zone_code = details.get('zoneCode')
            
            # Extract situation code to determine strength
            situation_code = play.get('situationCode', '')
            
            # Parse situation code: format is typically "XYZW" where:
            # X = away goalie, Y = away skaters, Z = home skaters, W = home goalie
            # Example: "1551" = 5v5 with both goalies (even strength)
            #          "1541" = 5v4 (power play for team with 5)
            #          "1451" = 4v5 (shorthanded for team with 4)
            # Info Gotten from: https://gitlab.com/dword4/nhlapi/-/issues/110#note_1582828385
            
            even_strength = None
            power_play = None
            short_handed = None
            empty_net = False
            
            if len(situation_code) == 4:
                home_goalie = int(situation_code[3])
                home_skaters = int(situation_code[2])
                away_skaters = int(situation_code[1])
                away_goalie = int(situation_code[0])
                
                # Determine empty net
                if team_id == game.get('awayTeam', {}).get('id'):
                    # Away team took the shot
                    empty_net = (home_goalie == 0)
                    # Determine strength for away team
                    if away_skaters == home_skaters:
                        even_strength = True
                        power_play = False
                        short_handed = False
                    elif away_skaters > home_skaters:
                        even_strength = False
                        power_play = True
                        short_handed = False
                    else:
                        even_strength = False
                        power_play = False
                        short_handed = True
                elif team_id == game.get('homeTeam', {}).get('id'):
                    # Home team took the shot
                    empty_net = (away_goalie == 0)
                    # Determine strength for home team
                    if home_skaters == away_skaters:
                        even_strength = True
                        power_play = False
                        short_handed = False
                    elif home_skaters > away_skaters:
                        even_strength = False
                        power_play = True
                        short_handed = False
                    else:
                        even_strength = False
                        power_play = False
                        short_handed = True
            
            # Create event dictionary
            event_dict = {
                'game_id': game_id,
                'game_type': game_type,
                'event_type': event_type,
                'event_id': play.get('eventId'),
                'period': period,
                'period_type': period_type,
                'time_in_period': time_in_period,
                'time_remaining': time_remaining,
                'team_id': team_id,
                'team_name': team_name,
                'shooter_name': shooter_name,
                'goalie_name': goalie_name,
                'shot_type': shot_type,
                'x_coordinate': x_coord,
                'y_coordinate': y_coord,
                'zone_code': zone_code,
                'empty_net': empty_net,
                'even_strength': even_strength,
                'power_play': power_play,
                'short_handed': short_handed,
                'situation_code': situation_code
            }
            
            events_list.append(event_dict)
    
    # Create DataFrame
    df = pd.DataFrame(events_list)
    
    return df