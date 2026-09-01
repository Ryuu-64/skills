class ExportTransport:
    def send(self, payload):
        return {"status": "sent", "payload": payload}
