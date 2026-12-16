"""Rank search results using BM25F, word positions, and question metadata."""
import heapq    #will be used for enabling O(N log K) top-k selection instead of sorting all matches
import json
import math

from .search import BarrelSearch
from .tokenizer import tokenize

FIELDS = ("title", "tags", "body", "answers")

class RankingSearch:

    def __init__(
        self,
        lexicon_path,
        barrel_dir,
        forward_index_path,
        doc_info_path, #metadata file path
        k1=1.2,
        b=0.75,
        title_weight=3.0,
        tag_weight=4.0,
        body_weight=1.0,
        answer_weight=0.5,
        position_weight=0.15,
        metadata_weight=0.15,
        delta_dir=None
        #removed coverage_weight,as default query is based on AND matching
    ):
        self.searcher = BarrelSearch(lexicon_path, barrel_dir, delta_dir)
        self.lexicon = self.searcher.lexicon

        self.k1 = k1
        #removed b, as we are using field specific b values for BM25F

        self.field_weights = {
            "title": title_weight,
            "tags": tag_weight,
            "body": body_weight,
            "answers": answer_weight
        }

        #length normalisation parameter for each field, used in BM25F
        #short fields need less length normalisation, so we use a lower b value for them
        self.field_b = {
            "title": 0.3,
            "tags": 0.2,
            "body": b,
            "answers": b
        }

        self.position_weight = position_weight
        self.metadata_weight = metadata_weight

        # Load document lengths and field lengths used for BM25F calculations
        self.field_lengths = self.load_field_lengths(forward_index_path)    # Load field lengths for each document
        self.length_sums = self.sum_field_lengths()
        self.avg_field_lengths = self.average_field_lengths()   # Calculate average field lengths

        self.metadata = self.load_metadata(doc_info_path)
        #removed previous logic as it was unused with BM25F
        #Largest log value of each metadata field, used for scaling.
        self.metadata_max = {field: max((math.log1p(max(0, info[field]))for info in self.metadata.values()),default=0.0)
            for field in ("score", "views", "answer_count")
        }

        # Documents added after the build count like any other document.
        if self.searcher.delta is not None:
            for entry in self.searcher.delta.entries:
                self.add_document(entry)

    @property
    def num_docs(self):
        """Read live, so documents added later change the IDF too."""

        return self.lexicon.num_docs

    def add_document(self, entry):
        """Register a new document: field lengths, averages, metadata.

        Called before the document's postings become visible, so a search
        never finds a document that has no metadata yet.
        """

        doc_id, lengths = entry["doc_id"], entry["lengths"]

        sums = [total + length for total, length in zip(self.length_sums, lengths)]
        self.field_lengths[doc_id] = lengths
        self.length_sums = sums
        self.avg_field_lengths = [total / len(self.field_lengths) for total in sums]

        self.metadata[doc_id] = entry["info"]

        for field in self.metadata_max:
            value = math.log1p(max(0, entry["info"][field]))
            self.metadata_max[field] = max(self.metadata_max[field], value)

    #helper function to calculate average field lengths
    def load_field_lengths(self, path):
        #gives dictionary mapping each document ID to a 4-item tuple of its field lengths
        """Return {doc_id: (title, tags, body, answers) lengths}."""

        field_lengths = {}

        with open(path, encoding="utf-8") as f:
            #Loops through the file one line at a time  
            for line in f:
                doc_text, separator, posting_text = (
                    line.rstrip("\n").partition("\t")
                )

                if not separator:
                    continue

                totals = [0, 0, 0, 0]

                for posting in posting_text.split():
                    parts = posting.split(":")

                    #if the posting does not have enough parts,skip it
                    if len(parts) < 5:
                        continue

                    #add the field lengths to the totals
                    for i in range(4):
                        #loops from 0 to 3 but adds the field lengths from parts[1] to parts[4] to totals[0] to totals[3] as parts[0] is the doc_id itself
                        totals[i] += int(parts[i + 1])
                #store the totals as a tuple in the field_lengths dictionary, with the doc_id as the key
                field_lengths[int(doc_text)] = tuple(totals)

        return field_lengths

    def sum_field_lengths(self):
        """Total length of each field over the whole collection."""

        return [
            #loop through each field index and calculate the total length for that field across all documents,do that for all fields
            #linear complexity O(N) 
            sum(lengths[i] for lengths in self.field_lengths.values())
            for i in range(len(FIELDS))
        ]

    #avg field lengths for each field across all documents, used for BM25F calculations
    def average_field_lengths(self):
        """Average length of each field over the whole collection."""

        count = len(self.field_lengths)

        #if there are no documents, return a list of zeros for each field
        if not count:
            return [0.0] * len(FIELDS)

        #returns a list of average lengths for each field
        return [total / count for total in self.length_sums]

    #shrinked the loading logic as the doc_info file is already made .json file in parser,so we can just load it directly into a dictionary
    def load_metadata(self, path):
        """Load doc_info.json written by the parser: {doc_id: details}."""

        with open(path, encoding="utf-8") as f:
            doc_info = json.load(f)

        return {int(doc_id): info for doc_id, info in doc_info.items()}

    #created a separate function for calculating IDF(measures rareness of a term) so it tells the search engine which words in the query actually matter.
    def idf(self, df):
        """Rarer words get a higher weight."""
        #used classic BM25 IDF formula
        return math.log(1 + (self.num_docs - df + 0.5) / (df + 0.5))

   #removed the previous BM25 implementation as it was unused and redundant

    def bm25f_score(self, field_tfs,idf, doc_id):
        #calculate BM25F score for a single search term in a document given its field term frequencies, precomputed IDF, and document ID
        """changed logic: BM25F: combine field frequencies first, then saturate once."""
        #takes precomputed idf (moved idf calculation outside)
    
        #stores the tuple
        lengths = self.field_lengths.get(doc_id, (0, 0, 0, 0))
        combined_tf = 0.0
        #loop through each field and its corresponding term frequency from the field_tfs tuple
        for i, field in enumerate(FIELDS):
            tf = field_tfs[i]

            if tf <= 0:
                continue

            average = self.avg_field_lengths[i]
            ratio = lengths[i] / average if average > 0 else 0.0
            b = self.field_b[field]

            #(1 - b + b * ratio) length normalisation factor for the field, where b is the field-specific length normalisation parameter and ratio is the ratio of the document's field length to the average field length
            #dividing tf penalizes longer fields while boosts shorter ones, multiplying by the field weight gives more importance to certain fields (title or tags) in the final score
            combined_tf += (
                self.field_weights[field] * tf / (1 - b + b * ratio)
            )
            #combined tf gives the sum for all fields

        if combined_tf <= 0:
            return 0.0
        #saturation
        return idf * combined_tf * (self.k1 + 1) / (combined_tf + self.k1)
    # medadata score function to give a small boost based on question quality(using views and scores from doc_info)
    def metadata_score(self, doc_id):
        """Give a small boost based on question quality and popularity."""
        # Use the metadata to calculate a score for the document
        info = self.metadata.get(doc_id)

        if info is None:
            return 0.0

        combined = (
            0.50 * self.normalise(info["score"], self.metadata_max["score"])
            + 0.25 * self.normalise(info["views"], self.metadata_max["views"])
            + 0.25 * self.normalise(
                info["answer_count"], self.metadata_max["answer_count"]
            )
        )
        
        return self.metadata_weight * combined


    @staticmethod
    def normalise(value, maximum):
        """Scale a value between zero and one using logarithms."""

        if maximum <= 0:
            return 0.0

        return math.log1p(max(0, value)) / maximum

    def search(self, query, limit=10, allow_partial=False):
        """Return ranked documents for a single- or multi-word query.

        By default a document must contain every query word. With
        allow_partial=True, a query with no full match falls back to
        documents containing some of the words, labelled "partial".
        Pass limit=None to get every matching document.
        """

        words = list(dict.fromkeys(tokenize(query)))

        if not words:
            return []
        #uses search obj to get the matching documents for the query
        matches = self.searcher.search_and(query)
        match_type = "all"

        if not matches and allow_partial:
            matches = self.searcher.search_or(query)
            match_type = "partial"

        if not matches:
            return []

        idfs = {}
        #calculate IDF for each query word and store it in a dictionary
        #rare words get a higher weight, so they contribute more to the final score
        for word in words:
            word_id = self.lexicon.get(word)

            if word_id is not None:
                #get rarety of the word
                idfs[word] = self.idf(self.lexicon.df[word_id])

        scored = []

        # Calculate the final score for each matching document
        for doc_id, word_postings in matches.items():
            bm25f = 0.0
            positions = 0.0
            #for each word in the query, get its posting for the current document and calculate its contribution to the BM25F score and position boost
            for word, posting in word_postings.items():
                parts = posting.split(":")
                field_tfs = [int(value) for value in parts[1:5]]
                first_body_pos = int(parts[5])

                bm25f += self.bm25f_score(field_tfs, idfs[word], doc_id)
                #words appearing earlier in the body get a higher boost, but only if they appear in the body at all
                if field_tfs[2] > 0 and first_body_pos >= 0:
                    positions += 1 / (1 + math.log1p(first_body_pos))

            position_boost = self.position_weight * positions / len(words)
            metadata_boost = self.metadata_score(doc_id)
            final_score = bm25f + position_boost + metadata_boost

            # More matched words first (only differs for partial results),
            # then higher score, then lower doc_id.
            #in and_searching len word postings give the same value for all docs, but in or_searching it will be different for each doc, so we use it as the first sorting key to prioritize docs with more matched words 
            #negative used to sort in descending order
            sort_key = (-len(word_postings), -final_score, doc_id)
            
            scored.append(
                (sort_key, bm25f, position_boost, metadata_boost)
            )

        if limit is None:
            scored.sort()
        else:
            scored = heapq.nsmallest(max(0, limit), scored)

        results = []

        for sort_key, bm25f, position_boost, metadata_boost in scored:
            _, negative_score, doc_id = sort_key
            info = self.metadata.get(doc_id, {})

            results.append({
                "doc_id": doc_id,
                "se_id": info.get("se_id"),
                "title": info.get("title", ""),
                "tags": info.get("tags", []),
                "question_score": info.get("score", 0),
                "views": info.get("views", 0),
                "answer_count": info.get("answer_count", 0),
                "date": info.get("date", ""),
                "snippet": info.get("snippet", ""),
                "match_type": match_type,
                "matched_terms": sorted(matches[doc_id]),
                "bm25_score": bm25f,
                "position_boost": position_boost,
                "metadata_boost": metadata_boost,
                "final_score": -negative_score
            })

        return results
