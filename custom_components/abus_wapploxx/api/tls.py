"""TLS settings for the device."""

import ssl


class ResumingSSLContext(ssl.SSLContext):
    """SSL context that resumes the previous TLS session.

    The device closes the connection after every answer and needs about three seconds
    for a full handshake, but only milliseconds to resume a session. asyncio does not
    resume sessions on its own.
    """

    _previous: ssl.SSLObject | None = None

    def wrap_bio(
        self,
        incoming: ssl.MemoryBIO,
        outgoing: ssl.MemoryBIO,
        server_side: bool = False,  # noqa: FBT001, FBT002
        server_hostname: str | bytes | None = None,
        session: ssl.SSLSession | None = None,
    ) -> ssl.SSLObject:
        """Start a connection with the session of the previous one."""
        if session is None and self._previous is not None:
            session = self._previous.session
        self._previous = super().wrap_bio(
            incoming, outgoing, server_side, server_hostname, session
        )
        return self._previous


def create_ssl_context() -> ResumingSSLContext:
    """Create the context for one device.

    The device has a generic, self-signed certificate, so it cannot be verified.
    It only offers RSA key exchange, which Python's own defaults leave out and
    OpenSSL's "DEFAULT" list still contains.
    """
    context = ResumingSSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    context.set_ciphers("DEFAULT")
    return context
