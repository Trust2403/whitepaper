import re

def chunk_text(text, max_tokens=500, overlap=50):
    """
    Splits text into overlapping chunks. Each chunk is approx `max_tokens` in length.
    Overlap helps preserve context between chunks.
    """
    # Normalize whitespace
    text = re.sub(r'\s+', ' ', text).strip()

    # Split into sentences
    sentences = re.split(r'(?<=[.!?]) +', text)

    chunks = []
    current_chunk = []
    current_length = 0

    for sentence in sentences:
        word_count = len(sentence.split())

        if current_length + word_count > max_tokens:
            # Save current chunk
            chunks.append(" ".join(current_chunk))

            # Start new chunk with overlap
            if overlap > 0:
                current_chunk = current_chunk[-overlap:]
                current_length = sum(len(s.split()) for s in current_chunk)
            else:
                current_chunk = []
                current_length = 0

        current_chunk.append(sentence)
        current_length += word_count

    # Add final chunk
    if current_chunk:
        chunks.append(" ".join(current_chunk))

    return chunks
