// Parse the input.
export function parsePort(input: string): number {
  // Ports outside this range are not valid for TCP or UDP.
  const port = Number(input);
  if (!Number.isInteger(port) || port < 1 || port > 65535) {
    throw new RangeError("invalid port");
  }
  return port;
}
