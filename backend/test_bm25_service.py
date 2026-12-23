import unittest

from app.services.bm25_service import BM25Service


class TestBM25Service(unittest.TestCase):
    def setUp(self):
        self.service = BM25Service()
        self.documents = [
            {
                "vector_id": "chunk_postgres",
                "content": "PostgreSQL stores relational data and document metadata."
            },
            {
                "vector_id": "chunk_embedding",
                "content": "The nomic-embed-text model creates vector embeddings."
            },
            {
                "vector_id": "chunk_weather",
                "content": "Weather forecasts describe rainfall and temperature."
            }
        ]

    def test_exact_keyword_match_ranks_relevant_chunk_first(self):
        results = self.service.rank("PostgreSQL document metadata", self.documents)
        self.assertTrue(results)
        self.assertEqual(results[0]["vector_id"], "chunk_postgres")

    def test_hyphenated_term_matches_separate_query_terms(self):
        results = self.service.rank("nomic embed text", self.documents)
        self.assertTrue(results)
        self.assertEqual(results[0]["vector_id"], "chunk_embedding")

    def test_stop_words_do_not_create_irrelevant_matches(self):
        unrelated_documents = self.documents[:2]
        results = self.service.rank("weather in Multan", unrelated_documents)
        self.assertEqual(results, [])

    def test_stop_word_only_query_returns_no_results(self):
        results = self.service.rank("what is in the", self.documents)
        self.assertEqual(results, [])

    def test_empty_query_raises_value_error(self):
        with self.assertRaises(ValueError):
            self.service.rank("   ", self.documents)

    def test_top_k_is_respected(self):
        results = self.service.rank(
            "document embedding weather", self.documents, top_k=2
        )
        self.assertLessEqual(len(results), 2)

    def test_tokenizer_preserves_negation(self):
        self.assertIn("not", self.service.tokenize("not supported by document"))


if __name__ == "__main__":
    unittest.main()
