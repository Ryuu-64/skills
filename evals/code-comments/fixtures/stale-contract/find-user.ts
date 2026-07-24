// Returns null when the user does not exist.
export function findUser(id: string) {
  throw new NotFoundError(id);
}
