const DEFAULT_MAX_ENTRIES = 1000;

/** Small bounded in-memory cache; created by the composition root and injected where needed. */
function createCache({ maxEntries = DEFAULT_MAX_ENTRIES, logger } = {}) {
  const store = new Map();
  return {
    set(key, value) {
      store.delete(key);
      store.set(key, value);
      if (store.size > maxEntries) store.delete(store.keys().next().value);
      if (logger) logger.debug(`Salvando no cache: ${key}`);
    },
    get: (key) => store.get(key),
  };
}

module.exports = { createCache };
