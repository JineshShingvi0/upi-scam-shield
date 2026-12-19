from pathlib import Path
import joblib

MODEL_PATH = Path(__file__).resolve().parents[2] / "ml" / "artifacts" / "scam_model.joblib"


class MLScamClassifier:
    def __init__(self, model_path: Path = MODEL_PATH):
        if not model_path.exists():
            raise FileNotFoundError(
                f"Trained model not found at {model_path}. Run: python backend/ml/train_model.py"
            )
        bundle = joblib.load(model_path)
        self.binary_pipeline = bundle["binary_pipeline"]
        self.type_pipeline = bundle["type_pipeline"]
        self.vectorizer = self.binary_pipeline.named_steps["tfidf"]
        self.clf = self.binary_pipeline.named_steps["clf"]
        self.feature_names = self.vectorizer.get_feature_names_out()
        self.coefs = self.clf.coef_[0]

    def predict(self, text: str) -> dict:
        clean_text = (text or "").strip()
        if not clean_text:
            return {
                "ml_score": 0,
                "predicted_scam_type": "safe",
                "top_triggers": [],
            }

        scam_prob = float(self.binary_pipeline.predict_proba([clean_text])[0][1])
        ml_score = int(round(scam_prob * 100))

        predicted_type = "safe"
        if ml_score >= 45:
            predicted_type = str(self.type_pipeline.predict([clean_text])[0])

        # Explainability: extract top n-grams pushing the score toward scam
        vec_row = self.vectorizer.transform([clean_text])
        contributions = []
        for idx, tfidf_val in zip(vec_row.indices, vec_row.data):
            impact = float(tfidf_val * self.coefs[idx])
            if impact > 0.05:
                contributions.append((self.feature_names[idx], impact))

        contributions.sort(key=lambda x: x[1], reverse=True)
        top_triggers = [word for word, _ in contributions[:5]]

        return {
            "ml_score": ml_score,
            "predicted_scam_type": predicted_type,
            "top_triggers": top_triggers,
        }
