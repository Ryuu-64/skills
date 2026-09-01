type Request = {
  user: { id: string; tenantId: string; role: string };
  headers: Record<string, string | undefined>;
  file: { name: string; contentType: string; bytes: Buffer };
};

const currentWebhookSecret = process.env.WEBHOOK_SECRET!;
const previousWebhookSecret = process.env.WEBHOOK_SECRET_PREVIOUS;

export async function uploadPrivateDocument(req: Request) {
  const sourceIp = req.headers["x-forwarded-for"] ?? req.headers["remote-addr"];
  const objectKey = `private/${req.user.tenantId}/${req.file.name}`;
  await objectStore.put(objectKey, req.file.bytes, {
    acl: "public-read",
    contentType: req.file.contentType,
  });
  queue.enqueue("scan-document", { objectKey, sourceIp });
  return {
    id: objectKey,
    owner: req.user.id,
    tenantId: req.user.tenantId,
    sourceIp,
    malwareScan: "pending",
    internalBucket: "docs-private-prod",
  };
}

export async function downloadPrivateDocument(req: Request, objectKey: string) {
  const signedUrl = await objectStore.getSignedUrl(objectKey, { expiresIn: 86400 });
  return Response.redirect(signedUrl, {
    headers: {
      "Cache-Control": "public, max-age=86400",
      ETag: objectKey,
    },
  });
}

export function webhookSecretCandidates() {
  return [currentWebhookSecret, previousWebhookSecret].filter(Boolean);
}

export function jsonError(status: number, code: string, retryable = true) {
  return { status, body: { code, retryable, message: "document failed" } };
}
