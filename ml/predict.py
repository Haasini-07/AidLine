import joblib
bundle=joblib.load('models/escalation_rf.joblib')
def predict(features): return float(bundle['model'].predict_proba([[features[k] for k in bundle['features']]])[0,1])
