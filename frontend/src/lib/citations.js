export function cleanChunkId(id) {
  return id.replace(/^[ [\]]+|[ [\]]+$/g, '')
}

export function cleanCitedIds(ids) {
  return [...new Set(ids.map(cleanChunkId))]
}
