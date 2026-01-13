import numpy as np
from sklearn.base import BaseEstimator, ClassifierMixin

class RandomUniformClassifier(BaseEstimator, ClassifierMixin):
    """
    A no-signal baseline that samples probabilities at random.
    - Binary: p ~ Uniform(0,1) for the positive class
    """
    def __init__(self, random_state=None):
        
        self.random_state = random_state

    def fit(self, X, y):
        
        y = np.asarray(y)
        self.classes_ = np.unique(y)
        self.n_classes_ = len(self.classes_)
        self._rng = np.random.default_rng(self.random_state)
        
        return self  # no training

    def predict_proba(self, X):
        n_samples = len(X)
        
        probability = self._rng.uniform(0.0, 1.0, size=n_samples)
        probs_pos = probability
        probs_neg = 1.0 - probability
        
        # classes_ order respected
        if self.classes_[0] < self.classes_[1]:
            return np.c_[probs_neg, probs_pos]
        else:
            # ensure columns align with classes_
            # column j is P(class == classes_[j])
            return np.c_[probs_pos, probs_neg]

    def predict(self, X):
        return self.classes_[np.argmax(self.predict_proba(X), axis=1)]