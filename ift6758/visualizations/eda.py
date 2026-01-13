from __future__ import annotations
from typing import Dict

from PIL import Image
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from .helper import add_target_goal_to_dataframe
from . import constants as C

def shot_comparison_figure(
    season_year: str,
    tidied_data: pd.DataFrame
    )-> go.Figure:
    """
    Compare shot types across all teams for a given season,
    overlaying goals on total shots.

    Parameters
    ----------
    df : pd.DataFrame
        Must contain ['gameid', 'shotType', 'eventType'] columns,
        where eventType ∈ {'shot', 'goal'}.
    season : str
        The season to analyze (e.g. '2023-2024').

    Returns
    -------
    pd.DataFrame
        Summary DataFrame with counts of shots, goals, and goal rate per shot type.
    """

    # Filter the dataframe by season
    season_df = tidied_data[tidied_data['game_id'].astype(str).str[:4] == season_year]

    # Group events by shot_type and event_type i.e "shots and goals"
    group_summary = (
        season_df.groupby(["shot_type", "event_type"])
        .size()
        .unstack(fill_value=0)
    )

    # Rename columns to match expected names
    if 'shot' in group_summary.columns:
        group_summary = group_summary.rename(columns={'shot': 'shots'})
    if 'goal' in group_summary.columns:
        group_summary = group_summary.rename(columns={'goal': 'goals'})

    # Get the goal rate across the season
    group_summary["goal_rate"] = group_summary["goals"] / group_summary["shots"]

    # Reset index to make shot_type a column
    group_summary_reset = group_summary.reset_index()

# Create Plotly figure
    fig = go.Figure()

    # Add shots bar
    fig.add_trace(go.Bar(
        x=group_summary_reset['shot_type'],
        y=group_summary_reset['shots'],
        name='Shots',
        marker_color='skyblue'
    ))

    # Add goals bar
    fig.add_trace(go.Bar(
        x=group_summary_reset['shot_type'],
        y=group_summary_reset['goals'],
        name='Goals',
        marker_color='red'
    ))

    # Update layout
    fig.update_layout(
        title=f'Shots vs Goals by Shot Type in {season_year}',
        xaxis_title='Shot Type',
        yaxis_title='Count',
        barmode='group',
        hovermode='x unified',
        template='plotly_white',
        height=600,
        width=1000
    )

    return fig



def shot_distance_goal_probability_over_seasons(
    season_start_year: str,
    season_end_year: str,
    tidied_data: pd.DataFrame
) -> go.Figure:
    """
    Analyze the relationship between shot distance and goal probability over seasons.

    Parameters
    ----------
    season_start_year : str
        The starting year (e.g. '2018').
    season_end_year : str
        The stopping year (e.g. '2020').
    tidied_data : pd.DataFrame
        Must contain ['game_id', 'shot_distance', 'event_type'] columns,
        where event_type ∈ {'shot', 'goal'}.

    Returns
    -------
    go.Figure
        Figure with distance binned analysis and goal probability trend.
    """
    
    # Get all years in range
    years = [str(y) for y in range(int(season_start_year), int(season_end_year) + 1)]
    num_seasons = len(years)

    # Create subplots (one per season)
    fig = make_subplots(
        rows=num_seasons, cols=1,
        subplot_titles=[f'Season {year}' for year in years],
        specs=[[{}] for _ in range(num_seasons)],
        vertical_spacing=0.12
    )

    # Process each season
    for idx, year in enumerate(years, 1):
        season_df = tidied_data[tidied_data['game_id'].astype(str).str[:4] == year]

        #update the  dataframe to include distance with helper logic
        df = add_target_goal_to_dataframe(season_df)
        # Create distance bins
        season_df_copy = df.copy()
        season_df_copy['distance_bin'] = pd.cut(
            season_df_copy['shot_distance'],
            bins=[0, 10, 20, 30, 40, 50, 100],
            labels=['0-10ft', '10-20ft', '20-30ft', '30-40ft', '40-50ft', '50+ft']
        )

        # Group by distance bin and event type
        group_summary = (
            season_df_copy.groupby(['distance_bin', 'event_type'])
            .size()
            .unstack(fill_value=0)
        )

        # Ensure 'shot' and 'goal' columns exist
        if 'shot' not in group_summary.columns:
            group_summary['shot'] = 0
        if 'goal' not in group_summary.columns:
            group_summary['goal'] = 0

        # Rename for clarity
        group_summary = group_summary.rename(
            columns={'shot': 'shots', 'goal': 'goals'}
        )

        # Calculate goal rate
        group_summary['goal_rate'] = group_summary['goals'] / group_summary['shots']
        group_summary_reset = group_summary.reset_index()

        # Add goal probability line for this season
        fig.add_trace(
            go.Scatter(
                x=group_summary_reset['distance_bin'],
                y=group_summary_reset['goal_rate'],
                mode='lines+markers',
                name=f'{year} Goal Rate',
                line=dict(width=3),
                marker=dict(size=8),
                showlegend=True
            ),
            row=idx, col=1
        )

        # Update y-axis label
        fig.update_yaxes(title_text='Goal Probability', row=idx, col=1)

    # Update x-axis label for bottom plot
    fig.update_xaxes(title_text='Distance from Goal', row=num_seasons, col=1)

    # Update layout
    fig.update_layout(
        title_text=f'Shot Distance vs Goal Probability by Season ({season_start_year}-{season_end_year})',
        hovermode='x unified',
        template='plotly_white',
        height=300 * num_seasons,
        width=1000
    )

    return fig

def shot_distance_type_goal_percentage_heatmap(
    season_year: str,
    tidied_data: pd.DataFrame
) -> go.Figure:
    """
    Analyze goal percentage as a function of both shot distance and shot type.
    Displays results as a heatmap for a given season.

    Parameters
    ----------
    season_year : str
        The season year to analyze (e.g. '2023').
    tidied_data : pd.DataFrame
        Must contain ['game_id', 'shot_distance', 'shot_type', 'event_type'] columns,
        where event_type ∈ {'shot', 'goal'}.

    Returns
    -------
    go.Figure
        Heatmap with distance bins on one axis and shot types on the other,
        with color intensity representing goal percentage.
    """

    # Filter the dataframe by season
    season_df = tidied_data[tidied_data['game_id'].astype(str).str[:4] == season_year]

    #update the  dataframe to include distance with helper logic
    df = add_target_goal_to_dataframe(season_df)
    # Create distance bins
    season_df_copy = df.copy()
    season_df_copy['distance_bin'] = pd.cut(
        season_df_copy['shot_distance'],
        bins=[0, 10, 20, 30, 40, 50, 100],
        labels=['0-10ft', '10-20ft', '20-30ft', '30-40ft', '40-50ft', '50+ft']
    )

    # Group by distance_bin and shot_type, then by event_type
    group_summary = (
        season_df_copy.groupby(['distance_bin', 'shot_type', 'event_type'])
        .size()
        .unstack(fill_value=0)
    )

    # Ensure 'shot' and 'goal' columns exist
    if 'shot' not in group_summary.columns:
        group_summary['shot'] = 0
    if 'goal' not in group_summary.columns:
        group_summary['goal'] = 0

    # Rename for clarity
    group_summary = group_summary.rename(
        columns={'shot': 'shots', 'goal': 'goals'}
    )

    # Calculate goal percentage
    group_summary['goal_percentage'] = np.where(
        group_summary['shots'] > 0,
        (group_summary['goals'] / group_summary['shots'] * 100).round(2),
        0
    )
    group_summary_reset = group_summary.reset_index()

    # Pivot to create matrix for heatmap: distance_bins as rows, shot_types as columns
    heatmap_data = group_summary_reset.pivot(
        index='distance_bin',
        columns='shot_type',
        values='goal_percentage'
    )

    # Create heatmap
    fig = go.Figure(data=go.Heatmap(
        z=heatmap_data.values,
        x=heatmap_data.columns,
        y=heatmap_data.index,
        colorscale='RdYlGn',
        text=heatmap_data.values,
        texttemplate='%{text:.1f}%',
        textfont={"size": 12},
        colorbar=dict(title='Goal %')
    ))

    # Update layout
    fig.update_layout(
        title=f'Goal Percentage by Shot Distance and Type in {season_year}',
        xaxis_title='Shot Type',
        yaxis_title='Distance from Goal',
        hovermode='closest',
        template='plotly_white',
        height=600,
        width=1000
    )

    return fig

def interactive_offense_heatmap(excess_by_team: Dict[str, np.ndarray],
                                x_edges: np.ndarray,
                                y_edges: np.ndarray,
                                season_label: str,
                                img_path: str = None,
                                diff_mode: str = 'difference',
                                colorscale_intensity: float = 1.0) -> go.Figure:
    
    # We modify the excess_by_team contents, so a deep copy prevents the input from changing
    copy = excess_by_team.copy()
    
    # Set the axis from the computed edges and transpose them to match the rotated figure
    Xc = (x_edges[:-1] + x_edges[1:]) / 2.0 
    Yc = (y_edges[:-1] + y_edges[1:]) / 2.0     

    X_axis = Yc                                  
    Y_axis = Xc[::-1]                            

    # Set the cap on the figure legend
    value_max = max(np.nanmax(np.abs(value)) for value in copy.values())
    
    # Flip and rotate the dataset to match the orientation of the heatmap
    teams = sorted(copy.keys())
    for team in teams:   
        copy[team] = np.rot90(copy[team].swapaxes(0, 1), k=2)
    initial_team = copy[teams[0]]

    # Initial the figure and match the axes with our modified axes
    fig = go.Figure()
    fig.update_xaxes(range=[X_axis.min(), X_axis.max()], visible=False)
    fig.update_yaxes(range=[Y_axis.min(), Y_axis.max()], visible=False,scaleanchor="x", scaleratio=85/100)

    # Simply because I didn't find a simple colorscheme I liked in the defaults 
    custom_colorscale = [
        [0,'rgb(0,0,255)'], 
        [0.5,'rgb(255,255,255)'], 
        [1,'rgb(255,0,0)']
    ]

    # Draw the heatmap
    fig.add_trace(go.Heatmap(
        z=initial_team * colorscale_intensity,
        x=X_axis, y=Y_axis,
        colorscale=custom_colorscale, zmid=0.0,
        zmin=-value_max * colorscale_intensity,
        zmax= value_max * colorscale_intensity,
        opacity=0.65,
        colorbar=dict(title=("Excess shots (%)" if diff_mode=="percent" else "Excess shots per 60"),len=0.9)
    ))

    # optional thin contour overlay (uses the same axes)
    fig.add_trace(go.Contour(
        z=initial_team, 
        x=X_axis, 
        y=Y_axis,
        showscale=False,
        contours=dict(coloring="none", start=-value_max, end=value_max, size=value_max/14.0),
        line=dict(color="rgba(0,0,0,0.3)", width=1.0),
        hoverinfo="skip", name="Contours"
    ))

    # Work with our image to make it fit our figure with the right orientation and scale
    if img_path:
        rink = Image.open(img_path).convert("RGBA").transpose(Image.ROTATE_270)
        w, h = rink.size
        rink_half = rink.crop((0, 0, w, h // 2))  # top half after rotation
        fig.add_layout_image(dict(
            source=rink_half,
            xref="x", 
            yref="y",
            x=X_axis.min(), 
            y=Y_axis.max(),
            sizex=X_axis.max() - X_axis.min(),
            sizey=Y_axis.max() - Y_axis.min(),
            sizing="stretch", 
            opacity=1.0, 
            layer="below"
        ))

    # Add a menu drop down for all teams in the season
    fig.update_layout(
        title=f"Offensive Shot Map 5v5 and PP — {season_label}",
        width=625, height=525,
        updatemenus=[{
            "buttons": [
                {"method": "restyle", "label": team, "args": [{"z": copy[team]}]}
                for team in teams
            ],
            "direction": "down", "x": 0.02, "y": 1.05, "xanchor": "left", "yanchor": "top"
        }]
    )
    return fig
    
        