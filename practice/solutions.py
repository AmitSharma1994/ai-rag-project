"""Reference answers. Try the exercises before opening this file."""
import time

def unique_documents(rows):
    seen = set()
    result = []
    for row in rows:
        key = (row['source_id'], row['version'])
        if key not in seen:
            seen.add(key)
            result.append(row)
    return result

def retry_call(fn, attempts=3):
    if attempts < 1:
        raise ValueError('attempts must be positive')
    for attempt in range(attempts):
        try:
            return fn()
        except TimeoutError:
            if attempt == attempts - 1:
                raise
            time.sleep(0.1 * 2 ** attempt)

def batches(items, size):
    if size <= 0:
        raise ValueError('size must be positive')
    batch = []
    for item in items:
        batch.append(item)
        if len(batch) == size:
            yield batch
            batch = []
    if batch:
        yield batch

if __name__ == '__main__':
    print(unique_documents([{'source_id':'a','version':1}, {'source_id':'a','version':1}, {'source_id':'a','version':2}]))
    print(list(batches(range(5), 2)))
    print(retry_call(lambda: 'success'))
