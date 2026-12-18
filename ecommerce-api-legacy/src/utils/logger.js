const LEVELS = { debug: 10, info: 20, warn: 30, error: 40 };

/** Minimal leveled logger. Never pass secrets, passwords or full card numbers to it. */
function createLogger({ level = 'info' } = {}) {
  const threshold = LEVELS[level] ?? LEVELS.info;
  const write = (name, sink) => (message, ...rest) => {
    if (LEVELS[name] >= threshold) sink(`[${new Date().toISOString()}] ${name.toUpperCase()} ${message}`, ...rest);
  };
  return {
    debug: write('debug', console.log),
    info: write('info', console.log),
    warn: write('warn', console.warn),
    error: write('error', console.error),
  };
}

module.exports = { createLogger };
