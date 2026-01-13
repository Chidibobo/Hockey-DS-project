from __future__ import annotations
import pandas as pd

def get_team_attacking_direction(df, team_id):
    """
    Determine which end of the rink a team attacks by analyzing their shot distribution.
    Returns 'right' if team shoots toward right goal (x=89), 'left' otherwise.
    """
    team_shots = df[df['team_id'] == team_id]
    offensive_shots = team_shots[team_shots['zone_code'] == 'O']
    
    if len(offensive_shots) == 0:
        return 'right'  # Default
    
    # If mean x is positive, team attacks right goal; if negative, attacks left goal
    mean_x = offensive_shots['x_coordinate'].mean()
    return 'right' if mean_x > 0 else 'left'


def determine_target_goal(row, attacking_direction_map):
    """
    Determine which goal a shot is directed at based on zone_code and team direction.
    
    Returns: tuple of (target_goal_name, distance_to_goal, target_coordinates)
    """
    x = row['x_coordinate']
    y = row['y_coordinate']
    zone_code = row['zone_code']
    team_id = row['team_id']
    
    left_goal = (-89, 0)
    right_goal = (89, 0)
    
    # Determine attacking direction
    attacking_dir = attacking_direction_map.get(team_id, 'right')
    
    # Determine target goal based on zone
    if zone_code == 'O':
        # Offensive zone - team shoots at opponent's goal
        if attacking_dir == 'right':
            target_goal = right_goal
            goal_name = 'right'
        else:
            target_goal = left_goal
            goal_name = 'left'
    elif zone_code == 'D':
        # Defensive zone - opponent shoots at this team's goal
        if attacking_dir == 'right':
            target_goal = left_goal
            goal_name = 'left'
        else:
            target_goal = right_goal
            goal_name = 'right'
    else:  # 'N' or other (neutral zone)
        # Use nearest goal
        dist_left = ((x - left_goal[0])**2 + (y - left_goal[1])**2)**0.5
        dist_right = ((x - right_goal[0])**2 + (y - right_goal[1])**2)**0.5
        if dist_left < dist_right:
            target_goal = left_goal
            goal_name = 'left'
        else:
            target_goal = right_goal
            goal_name = 'right'
    
    # Calculate distance to target goal
    distance = ((x - target_goal[0])**2 + (y - target_goal[1])**2)**0.5
    
    return goal_name, distance, target_goal


def add_target_goal_to_dataframe(tidied_data: pd.DataFrame) -> pd.DataFrame:
    """
    Add target goal information to the dataframe.
    
    Parameters
    ----------
    tidied_data : pd.DataFrame
        Must contain ['team_id', 'zone_code', 'x_coordinate', 'y_coordinate'] columns.
    
    Returns
    -------
    pd.DataFrame
        Original dataframe with three new columns:
        - target_goal: 'left' or 'right'
        - shot_distance: distance to target goal in feet
        - target_coordinates: tuple of goal coordinates
    """
    df = tidied_data.copy()
    
    # Build attacking direction map for all teams
    unique_teams = df['team_id'].unique()
    attacking_directions = {
        team_id: get_team_attacking_direction(df, team_id) 
        for team_id in unique_teams
    }
    
    # Apply to dataframe
    df[['target_goal', 'shot_distance', 'target_coordinates']] = df.apply(
        lambda row: determine_target_goal(row, attacking_directions),
        axis=1,
        result_type='expand'
    )
    
    return df