from __future__ import annotations
import pandas as pd
import numpy as np

def switch_team_fix_side(df):
    '''
    Changing coordinates (x,y) -> (-x,-y) in second period or overtime periods so that teams have fix side in a game
    '''
    df1 =df.copy()    
    df1.loc[df1["period"]%2 == 0,["x_coordinate","y_coordinate"]] = df1.loc[df1["period"]%2 == 0,["x_coordinate","y_coordinate"]]*(-1)
    #adding a column with the side of the shot
    df1["side_shot"] = df1["x_coordinate"].map(lambda x: np.sign(x))
    return df1 


def get_team_attacking_direction(df,game_id,team_id):
    """
    Determine which end of the rink a team attacks per game by computing mode of sing of shot x_coordinate.
    Returns '1' if team shoots toward right goal (x=89), '-1' otherwise.
    """
    team_shots = df[(df['game_id']==game_id)&(df['team_id'] == team_id)]
    if team_shots.empty:
        return 1 #default attacking direction right
    
    else:
        mode_result = team_shots["side_shot"].mode()
        
        if mode_result.empty or (mode_result[0] == 0):
            return 1 #default attacking direction right
        else:
            return mode_result[0]
    
   


def determine_target_goal(row,attacking_direction_map):
    """
    Determine which goal a shot is directed at based on attacking direction.
    
    Returns: tuple of (target_goal_name, distance_to_goal, target_coordinates)
    """
    game_id = row['game_id']
    x = row['x_coordinate']
    y = row['y_coordinate']
    team_id = row['team_id']
    attacking_dir = attacking_direction_map.get((game_id,team_id))
    left_goal = (-89, 0)
    right_goal = (89, 0)
    
    # Determine attacking direction
    if attacking_dir == 1:
        target_goal = right_goal
        goal_name = 'right'
    else:
        target_goal = left_goal
        goal_name = 'left'
    
    # Calculate distance to target goal
    distance = ((x - target_goal[0])**2 + (y)**2)**0.5
    
    return goal_name, distance, target_goal


def add_target_goal_to_dataframe1(tidied_data: pd.DataFrame) -> pd.DataFrame:
    """
    Add target goal information to the dataframe.
    Switch all teams to a fixed side of the rink at each game.
    
    Parameters
    ----------
    tidied_data : pd.DataFrame
        Must contain ['game_id','team_id', 'zone_code', 'x_coordinate', 'y_coordinate'] columns.
    
    Returns
    -------
    pd.DataFrame
        Original dataframe with three new columns:
        - target_goal: -1 or 1
        - shot_distance: distance to target goal in feet
        - target_coordinates: tuple of goal coordinates
    """
    #fix side of team by game and adds side_shot column
    df = switch_team_fix_side(tidied_data.copy())
    
    # Build attacking direction map for all pairs (game,team)
    unique_teams = list(df[['game_id','team_id']].drop_duplicates().itertuples(index=False, name=None))
    attacking_directions = {
       (game_id, team_id): get_team_attacking_direction(df,game_id,team_id) 
        for (game_id,team_id) in unique_teams
    }
    
    # Apply to dataframe
    df[['target_goal', 'shot_distance', 'target_coordinates']] = df.apply(
        lambda row: determine_target_goal(row, attacking_directions),
        axis=1,
        result_type='expand'
    )
    
    return df