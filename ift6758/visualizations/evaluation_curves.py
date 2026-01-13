from matplotlib import pyplot as plt
import pandas as pd
import numpy as np
from sklearn.calibration import CalibrationDisplay, calibration_curve
from sklearn.metrics import RocCurveDisplay

def roc_curve_plot(y_true: pd.Series, models_and_scores = dict[str, any]):
    
    fig, ax = plt.subplots(figsize=(6, 5))
    for name, model_and_score in models_and_scores.items():
        
        RocCurveDisplay.from_predictions(
            y_true,
            model_and_score['y_pred_score'],
            name=name,
            curve_kwargs=dict(color=model_and_score['color']),
            despine=True,
            ax=ax
        )
    
    ax.set_title("Goal VS Shots ROC curves")
    ax.set_xlabel("False Positive Rate")
    ax.set_ylabel("True Positive Rate")
    ax.legend(loc="lower right")
    ax.grid(True)
    plt.tight_layout()


def goal_rate_plot(y_true: pd.Series, models_and_scores=dict[str, any]):
    
    fig, ax = plt.subplots(figsize=(6, 5))
    for name, model_and_score in models_and_scores.items():
        
        goals = pd.DataFrame({'y_true': y_true.values, 'y_score': model_and_score['y_pred_score']})
        goals['percentile'] = pd.qcut(goals['y_score'], q=10, labels=False)
        
        goal_rates = goals.groupby('percentile')['y_true'].mean()*100
        ax.plot((goal_rates.index + 1) * 10, goal_rates.values, marker='o', color=model_and_score['color'], label=name)
        
    plt.gca().invert_xaxis()
    ax.set_xlabel('Shot probability model percentile')
    ax.set_ylabel('Goal Rate (#goals / total shots) %')
    ax.set_title('Goal Rate')
    ax.set_ylim(0, 100)
    ax.grid(True)
    ax.legend(loc='upper right')
    plt.tight_layout()

def cumulative_proportion_goals(y_true: pd.Series, models_and_scores=dict[str, any]):
    
    fig, ax = plt.subplots(figsize=(6, 5))
    for name, model_and_score in models_and_scores.items():
        
        goals = pd.DataFrame({'y_true': y_true.values, 'y_score': model_and_score['y_pred_score']})
        goals = goals.sort_values(by='y_score', ascending=False).reset_index(drop=True)
        total_goals = goals['y_true'].sum()
        
        goals['cumulative_goals'] = goals['y_true'].cumsum()
        goals['cumulative_goal_prop'] = goals['cumulative_goals'] / total_goals * 100
        goals['percentile'] = np.linspace(0, 100, len(goals))
        
        ax.plot(100 - goals['percentile'], goals['cumulative_goal_prop'], color=model_and_score['color'], linewidth=2, label=name)
        
    ax.set_xlabel('Shot probability model percentile')
    ax.set_ylabel('Proportion')
    ax.set_title('Cumulative % of goals')
    ax.grid(True)
    ax.legend(loc='upper left')
    ax.set_ylim(0, 100)
    ax.set_xlim(100, 0)
    plt.tight_layout()
    
def reliability_diagram(y_true: pd.Series, models_and_scores=dict[str, any]):
    
    fig, ax = plt.subplots(figsize=(6, 5))
    for name, model_and_score in models_and_scores.items():
        
        prob_true, prob_pred = calibration_curve(y_true, model_and_score['y_pred_score'], n_bins=20)
        ax.plot(prob_pred, prob_true, marker='o', linewidth=2, label=name, color=model_and_score['color'])
        
    ax.plot([0, 1], [0, 1], 'k--', label='Perfectly calibrated', color='gray')

    ax.set_title('Reliability Diagram')
    ax.set_xlabel('Mean predicted probability')
    ax.set_ylabel('Fraction of positives')
    ax.grid(True)
    ax.legend(loc='upper left')
    ax.set_xlim([0, 1])
    ax.set_ylim([0, 1])
    plt.tight_layout()
        

    