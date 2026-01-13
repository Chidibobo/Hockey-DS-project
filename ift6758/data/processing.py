# from sklearn.compose import ColumnTransformer
# from sklearn.impute import IterativeImputer, SimpleImputer
# from sklearn.pipeline import Pipeline
# from sklearn.preprocessing import OneHotEncoder, RobustScaler
from sklearn.discriminant_analysis import StandardScaler
from sklearn.preprocessing import OneHotEncoder
from ift6758.visualizations.helper1 import add_target_goal_to_dataframe1
import numpy as np
import pandas as pd 
    
def split_features_labels(df: pd.DataFrame, label_column: str) -> tuple[pd.DataFrame, pd.Series]:
    
    if label_column not in df.columns:
        raise KeyError(f"Column: {label_column} does not exist in the provided Data Frame.")
    
    y = df[label_column]
    X = df.drop(columns=[label_column])
    
    return (X, y)

def feature_process(df: pd.DataFrame, label_column: str) -> tuple[pd.DataFrame, pd.Series]:
    
    df = df.copy()
    
    for col in ['x_coordinate', 'y_coordinate', 'shot_distance', 'shot_angle']:
        median_val = df[col].median()
        df[col].fillna(median_val, inplace=True)

    # Impute categorical column with mode
    df['shot_type'].fillna(df['shot_type'].mode()[0], inplace=True)


    # Impute 'speed' with median + create missing flag
    df['speed_missing'] = df['speed'].isna().astype(int)
    df['speed'].fillna(df['speed'].median(), inplace=True)
    
    # Fill with placeholder (-1) + create missing flags
    for col in ['last_event_x_coordinate', 'last_event_y_coordinate', 'distance_from_last_event']:
        df[col + '_missing'] = df[col].isna().astype(int)
        df[col].fillna(-1, inplace=True)
        
    (X, y) = split_features_labels(df, label_column)
    
    num_cols = X.select_dtypes(include=[np.number]).columns.tolist()
    cat_cols = X.select_dtypes(exclude=[np.number, bool]).columns.tolist()
    
    scaler = StandardScaler()
    X_scaled = X.copy()
    X_scaled[num_cols] = scaler.fit_transform(X[num_cols])
    
    if len(cat_cols) > 0:
        encoder = OneHotEncoder(handle_unknown='ignore', sparse_output=False)
        X_cat = pd.DataFrame(encoder.fit_transform(X[cat_cols]), columns=encoder.get_feature_names_out(cat_cols), index=X.index)
        X_cat = X_cat.drop(columns=['last_event_type_game-end', 'last_event_type_goal', 'last_event_type_penalty', 'last_event_type_period-end', 'last_event_type_period-start', 'last_event_type_stoppage'], errors='ignore')
        
    X_scaled = pd.concat([X_scaled.drop(columns=cat_cols), X_cat], axis=1)
    
    return (X_scaled, y)
    

def feature_augment_preliminary(df: pd.DataFrame) -> pd.DataFrame:
    
    df = df.copy()
    
    # Parse time and calculate game_seconds (vectorized)
    time_dt = pd.to_datetime(df['time_in_period'], format='%M:%S')
    df['game_seconds'] = (
        (df['period'] - 1) * 20 * 60 + 
        time_dt.dt.minute * 60 + 
        time_dt.dt.second
    )
    
    df['empty_net'] = df['empty_net'].astype(int)
    
    # Calculate is_goal
    df['is_goal'] = (df['event_type'] == 'goal').astype(int)
    
    # Calculate shot_angle (vectorized)
    x = df['x_coordinate']
    y = df['y_coordinate']
    h = df['shot_distance']
    
    shot_mask = df['event_type'].isin(['shot', 'goal'])
    df['shot_angle'] = np.nan
    
    # For shots with distance > 1
    valid_shot_mask = shot_mask & (h > 1)
    angle_base = np.arccos(np.abs(89 - x[valid_shot_mask]) / h[valid_shot_mask])
    df.loc[valid_shot_mask, 'shot_angle'] = np.where(
        y[valid_shot_mask] >= 0, 
        angle_base, 
        -angle_base
    )
    
    # For shots with distance <= 1
    zero_dist_mask = shot_mask & (h <= 1)
    df.loc[zero_dist_mask, 'shot_angle'] = 0
    
    return df
    
def feature_augment_data(df: pd.DataFrame) -> pd.DataFrame:
    
    df = df.copy()
    shifted_df = df.shift(1)
    
    # Only calculate features for shot events
    shot_mask = df['event_type'].isin(['shot', 'goal'])
    
    # Shift for previous event features (vectorized)
    df['last_event_type'] = np.where(shot_mask, shifted_df['event_type'], np.nan)
    df['last_event_x_coordinate'] = np.where(shot_mask, shifted_df['x_coordinate'], np.nan)
    df['last_event_y_coordinate'] = np.where(shot_mask, shifted_df['y_coordinate'], np.nan)
    df['last_game_seconds'] = np.where(shot_mask, shifted_df['game_seconds'], np.nan)
    df['last_shot_angle'] = np.where(shot_mask, shifted_df['shot_angle'], np.nan)  
    
    # Calculate delta and distance from last event
    df['delta_from_last_event_seconds'] = np.where(shot_mask, (
        df['game_seconds'] - df['last_game_seconds']
    ), np.nan)
    
    df['distance_from_last_event'] = np.where(shot_mask, np.hypot(
        df['x_coordinate'] - df['last_event_x_coordinate'],
        df['y_coordinate'] - df['last_event_y_coordinate']
    ), np.nan)
    
    # Rebound flag
    df['rebound'] = df['event_type'].isin(['shot', 'goal']) & df['last_event_type'] == 'shot'
    
    # Shot angle change (only for rebounds and shots)
    df['shot_angle_change'] = np.where(
        shot_mask & df['rebound'],
        np.abs(df['shot_angle'] - df['last_shot_angle']),
        0
    )
    
    # Speed calculation (avoid division by zero)
    df['speed'] = np.where(
        df['delta_from_last_event_seconds'] > 0,
        df['distance_from_last_event'] / df['delta_from_last_event_seconds'],
        0
    )
    
    return df
    
def feature_engineer_df(tidy_df: pd.DataFrame, wanted_features: list[str]= ['shot_distance','shot_angle','is_goal','empty_net'])->pd.DataFrame:
    '''
    Further processing tidy dataframe

    Parameters
    ----------
    df : pd.DataFrame
        Must contain ['shot_distance', 'target_coordinates','eventType','empty_net'] columns,
        where eventType ∈ {'shot', 'goal'}.


    Returns
    -------
    pd.DataFrame
        Summary DataFrame containing only shot_distance, shot_angle, is_goal,empty_net
    
    '''
    df = tidy_df.copy()
    augmented_df = add_target_goal_to_dataframe1(df)
    
    # Flip coordinates for left-side attacks (vectorized)
    left_mask = augmented_df['target_goal'] == 'left'
    augmented_df.loc[left_mask, ['x_coordinate', 'y_coordinate']] *= -1
    
    # Apply feature augmentation (now vectorized)
    augmented_df = feature_augment_preliminary(augmented_df)
    augmented_df = feature_augment_data(augmented_df)
    
    return augmented_df.loc[augmented_df['event_type'].isin(['shot', 'goal']), wanted_features]
   