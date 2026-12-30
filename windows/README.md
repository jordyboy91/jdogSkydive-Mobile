# Skydive Mobile Windows Host (MVP)

This folder adds a Windows 10/11 host path while preserving the Android app and existing macOS host.

## Implemented

- H.264 desktop capture through FFmpeg gdigrab.
- Existing Android QR enrollment and persistent device public keys.
- TLS on an explicitly selected private LAN IPv4 address. The certificate SHA-256 fingerprint is included in the pairing link.
- One paired viewer at a time.
- Optional mouse movement, click and drag control, disabled by default.
- Heartbeat timeout, bounded video frames in flight, and release of a held mouse button when a session ends.
- Refuses to start if the Windows input desktop cannot be opened.

## Not implemented in this MVP

- Forwarding the Android microphone into a Windows virtual microphone.
- Skydive-specific keyboard shortcuts or direct ChatGPT control.
- Windows lock-screen sign-in or remote unlock.
- Tailscale/Headscale identity verification and off-LAN pairing.
- Signed installer or Windows service.

The Android interface may still contain microphone controls, but this host reports audio mode OFF and discards incoming audio packets. Phone audio is NOT connected to Windows.

## Requirements

- Windows 10/11, interactive logged-in desktop.
- Python 3.11+.
- FFmpeg available as ffmpeg.exe on PATH.
- Existing Skydive Mobile Android app.
- Both devices on the same trusted private Wi-Fi/LAN.

## Install

Open PowerShell in this folder:

    Set-ExecutionPolicy -Scope Process Bypass
    .\install.ps1

Find the PC private IPv4 with ipconfig. Select the Wi-Fi adapter address reachable from the phone. Do not expose port 8443 to the public internet.

## Start view-only

    .\run.ps1 -Ip 192.168.1.20

Scan the QR code from Android. The pairing token expires after five minutes and enrollment is one-time. Paired device public keys are stored under %LOCALAPPDATA%\SkydiveMobile.

## Enable mouse control

Only after confirming the phone is yours and paired over a trusted network:

    .\run.ps1 -Ip 192.168.1.20 -EnableControl

Control is opt-in for each host launch. Stop with Ctrl+C to end the session. A disconnected or timed-out session releases a held mouse button.

## Firewall

Allow inbound TCP 8443 only on the Private Windows network profile. Do not create a Public-profile or internet-wide firewall rule. If Windows prompts for network access, choose Private networks only.

## Troubleshooting

- FFmpeg not found: install FFmpeg, reopen PowerShell and rerun the host.
- Address binding fails: check ipconfig and select the PC active private IPv4.
- Phone cannot connect: confirm both devices share Wi-Fi, device-to-device traffic is allowed, and TCP 8443 is allowed on the Private profile.
- Black or frozen capture: unlock Windows, keep the host in the interactive user session, and check for secure prompts.
- Pairing certificate changed: Android may require pairing again. Do not clear app data unless you intend to remove paired devices.

## Security

The host binds only to the explicitly selected private IPv4. TLS is used with a self-signed certificate whose SHA-256 fingerprint is included in the pairing URI. The pairing code is short-lived, devices prove possession of their private key, and only one viewer can be active. Media is not sent through a cloud relay.

This is an early MVP. Use only on a trusted private network. Do not port-forward it or publish the pairing URL.
