from typing import Tuple
import numpy as np
import pandas as pd
from . import constants as C

# Class to manage our coodinate system and transformations that need to happen to it based on different use cases
class RinkCoordinateConverter:
    
    def standardize_coordinate_to_attacking_side(self, row: pd.Series) -> pd.Series:
        if row['x_coordinate'] < 0.0:
            row['x_coordinate'] = row['x_coordinate'] * -1
            row['y_coordinate'] = row['y_coordinate'] * -1
            
        return row
    
    # Does a simple but effective swap from origin to defined half rink attacking side
    def standardize_coordinates_to_attacking_side(self, df: pd.DataFrame) -> pd.DataFrame:
        #Do not modify the input DF
        copy = df.copy()

        copy = copy.apply(self.standardize_coordinate_to_attacking_side, axis=1)
        return copy
        
        