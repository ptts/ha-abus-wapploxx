# Interface of the wAppLoxx Control

ABUS does not document this interface. Everything here was observed on a wAppLoxx
Control in December 2026: in the scripts of its web page, and with a normal user. What
was not observed is marked **unconfirmed**. The exact types are in
[payloads.py](../custom_components/abus_wapploxx/api/payloads.py).

## Connection

- `thttpd/2.26` with HTTP/1.0. The device closes the connection after every answer.
- Only `GET`. Every request carries `ts` (milliseconds) and `Source=Webpage`.
- TLS 1.2 with RSA key exchange only (`AES256-GCM-SHA384` and others). Python's default
  cipher list does not contain it, so the handshake fails without `set_ciphers`.
- The certificate is self-signed and generic.
- A full TLS handshake takes about 3 s. A resumed one takes about 0.03 s, and a
  whole request then about 0.2 s. This is why the client resumes TLS sessions.
- Some pages arrive without any HTTP headers after the status line.

## Session

`login.cgi` expects `Username` and `Password`, each in Base64 of UTF-8, and sets the
cookie `SESSION`. Credentials are part of the URL, so URLs must never be logged.

| `ErrMsg` | Meaning | What the client does |
|---|---|---|
| `UNAUTH` | Wrong username or password | Stops and asks for new credentials |
| `LOGIN_IP_BLOCKED`, `LOGIN_ACCOUNT_BLOCKED` | Too many failed logins | Waits for `BlockTime` seconds |
| `ACCOUNT_LOGGED` | This user already has a session | Tries again later |
| `UNAVAILABLE_BY_ADMIN` | An administrator is logged in | Tries again later |
| `TOO_MANY_USERS`, `UNAVAILABLE` | No free session, or user not available | Tries again later |

- One session per user. `logout.cgi` ends it.
- HTTP 401 means that the session is gone.
- The device counts 600 s down and then ends the session. `getPanelStatus.cgi` and
  `getSystemStatus.cgi` with `PauseAutoLogout=OFF` do not reset the counter. Loading
  `user_smartloxx.cgi`, or `PauseAutoLogout=ON`, does.

## Cylinders

`user_smartloxx.cgi` returns HTML with `var gSmartloxxList={...};`. The object is
valid JSON.

- `ID` is the slot and is used in commands. `HwId` belongs to the hardware and is empty
  for an empty slot. The integration identifies doors by `HwId`: a slot that is reused
  for another door must not inherit the old entity.
- `Cluster`: a cylinder with a value other than `0` is blocked in the web page while
  the alarm system is armed or changing.
- The web page shows at most 20 cylinders.

## Status

`getPanelStatus.cgi` returns JSON. The web page reads it every two seconds.

- `Armed`: `ON`, `OFF`, `BUSY` or `UNKNOWN`.
- `AvailableLoxx`: IDs of the cylinders this user may release now.
- `RemoteAccessTime`: remaining release time at the same index, `0` if not released.
  Unit **unconfirmed**, probably seconds.
- `ReadyForSet` and `SetUnset` also depend on the rights of the user. Both are `OFF`
  for a user without the right to arm.
- `Alarmed` was always `UNKNOWN`. Its other values are **unconfirmed**, so there is no
  entity for it.

## Commands

`setRemoteAccess.cgi` with `LoxxId` and `Action` (`Start` or `Stop`) answers with
`Status` and `ErrMsg`.

`setPanel.cgi` with `Action=Arm` or `Action=Disarm` answers the same way. Its effect is
**unconfirmed** on a real device. The rules come from the web page:

- `SetUnset` must be `ON`, or `SET_ONLY` for arming only.
- Arming needs `ReadyForSet=ON`.
- Nothing is possible while `Armed` is `BUSY` or `UNKNOWN`.

A third action, `ForcedDisarm`, can cause a false alarm according to the web page. The
integration does not use it.
