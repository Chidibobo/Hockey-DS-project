import pandas as pd
import numpy as np
from .bin_smoothing import *


# Takes any array and computes the normalized counts on our grid dimensions and binsize
def shots_per60minutes_grid(df: pd.DataFrame, 
                            x_edges: np.ndarray, 
                            y_edges: np.ndarray, 
                            total_minutes: float) -> np.ndarray:
    
    counts = hist2d(df, x_edges, y_edges)
    return (counts / total_minutes) * 60.0

# Compute league average rate per 60 minutes
def compute_league_avg_rate(season_shots: pd.DataFrame, 
                            x_edges: np.ndarray, 
                            y_edges: np.ndarray, 
                            game_count: int) -> np.ndarray:
    
    # The 2 multiplication factor is to account for the sum of team minutes in a league season (every game = minutes of that game * 2)
    total_minutes = 60.0 * game_count * 2
    return  shots_per60minutes_grid(season_shots, x_edges, y_edges, total_minutes=total_minutes)

# Compute team excess rate per 60 minutes
def compute_team_excess_rate(team_season_shots: pd.DataFrame, 
                             league_avg_rate: np.ndarray, 
                             x_edges: np.ndarray,
                             y_edges: np.ndarray, 
                             team_game_count: int, 
                             diff_mode: str='difference', 
                             smoothing_sigma_bins: float=0.0, 
                             thetha_deg: float=0.0, 
                             binsize_ft: float=2.0) -> np.ndarray:
    total_team_minutes = 60.0 * team_game_count
    
    team_rate = shots_per60minutes_grid(team_season_shots, x_edges, y_edges, total_minutes=total_team_minutes)
    if smoothing_sigma_bins > 0:
        team_rate = real_gaussian_smooth_2D(team_rate, smoothing_sigma_bins / binsize_ft, smoothing_sigma_bins / binsize_ft, theta_deg=thetha_deg)
        league_avg_rate = real_gaussian_smooth_2D(league_avg_rate, smoothing_sigma_bins / binsize_ft, smoothing_sigma_bins / binsize_ft, theta_deg=thetha_deg)
        
    diff = team_rate - league_avg_rate
    if diff_mode == "percent":
        return np.where(league_avg_rate > 1e-9, diff / league_avg_rate * 100.0, 0.0)
    
    return diff