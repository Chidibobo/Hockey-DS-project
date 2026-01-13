import math
import pandas as pd
import numpy as np
from typing import Tuple
from . import constants as C

# Genearte the half rink grid we need; binsize_in_ft is 2.0 after many trials and errors
def generate_half_rink_grid(binsize_ft: float= 2.0) -> Tuple[np.ndarray, np.ndarray]:
    x_edges = np.arange(C.X_MIN_HALF, C.X_MAX_HALF + binsize_ft, binsize_ft)
    y_edges = np.arange(C.Y_MIN, C.Y_MAX + binsize_ft, binsize_ft)
    
    return x_edges, y_edges

# Compute the 2D histogram of counts for whatever input array following our dataset feet coordinates
def hist2d(df: pd.DataFrame, x_edges: np.ndarray, y_edges: np.ndarray) -> np.ndarray:
    x = df['x_coordinate'].to_numpy()
    y = df['y_coordinate'].to_numpy()
    
    H, _, _ = np.histogram2d(x, y, bins=[x_edges, y_edges])
    
    # We transpose here because our rows are Y and our columns are X
    return H.T

# Implement a gaussian kernel 2d method to create a bleed of peek over a radius that fits most of our data. This method was heavily researched online.
def gaussian_kernel_2D(sigma_x_bins: float, sigma_y_bins: float | None = None, tetha_deg: float = 0.0, radius_bins: int | None = None, normalize: bool = True) -> np.ndarray:
    if sigma_y_bins is None:
        sigma_y_bins = sigma_x_bins
        
    if sigma_x_bins <= 0 or sigma_y_bins <= 0:
        return np.array([[1.0]], dtype=float)
    
    sigma_max = max(sigma_x_bins, sigma_y_bins)
    if radius_bins is None:
        # 3 * sigma is approx 99.7% of data
        radius_bins = max(1, int(np.ceil(3.0 * sigma_max)))
    
    # Center Kernel Coordinates at (0,0)
    y = np.arange(-radius_bins, radius_bins + 1, dtype=float)
    x = np.arange(-radius_bins, radius_bins + 1, dtype=float)
    X, Y = np.meshgrid(x, y)
    
    tetha_rad = np.deg2rad(tetha_deg)
    cos_tetha, sin_tetha = np.cos(tetha_rad), np.sin(tetha_rad)
    
    principal_axis_x = cos_tetha * X + sin_tetha * Y
    principal_axis_y = -sin_tetha * X + cos_tetha * Y
    
    kernels = np.exp(-0.5 * ((principal_axis_x / sigma_x_bins) ** 2 + (principal_axis_y / sigma_y_bins) ** 2))
    return kernels

# Applies symmetrical padding on our grid based on the data kernels that we computed.
def convolve_2d(grid: np.ndarray, kernel: np.ndarray) -> np.ndarray:
    grid_y, grid_x = grid.shape
    kernel_y, kernel_x = kernel.shape
    padding_y = kernel_y // 2
    padding_x = kernel_x // 2
    
    padded_grid = np.pad(grid, ((padding_y, padding_y), (padding_x, padding_x)), mode="reflect")
    
    fy = padded_grid.shape[0] + kernel_y - 1
    fx = padded_grid.shape[1] + kernel_x - 1
    
    fg = np.fft.rfftn(padded_grid, s=(fy, fx))
    fk = np.fft.rfftn(kernel, s=(fy, fx))
    conv = np.fft.irfftn(fg * fk, s=(fy, fx)).real
    
    y0 = padding_y + (kernel_y - 1)
    x0 = padding_x + (kernel_x - 1)
    
    result = conv[y0 : y0 + grid_y, x0 : x0 + grid_x]
    return result

# Applies a gaussian smoothing effect by leveraging the above methods.
def real_gaussian_smooth_2D(grid: np.ndarray, sigma_x_bins: float, sigma_y_bins: float | None = None, theta_deg: float = 0.0) -> np.ndarray:
    kernels = gaussian_kernel_2D(sigma_x_bins, sigma_y_bins=sigma_y_bins, tetha_deg=theta_deg)
    return convolve_2d(grid, kernels)
    
    
    