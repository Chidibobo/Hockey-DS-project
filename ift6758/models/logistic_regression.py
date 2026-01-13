from sklearn.linear_model import LogisticRegression


def build_model(config):
    """
    Build a Logistic Regression model using the configuration dictionary.
    Returns a scikit-learn pipeline with preprocessing + model.
    """
    model =  LogisticRegression()
    return model