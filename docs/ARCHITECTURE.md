# Architecture Overview - v205 Enhanced

## High-Level Design
Modular paper-only system with enhanced strategy (MFI, OBV, Heikin-Ashi direction proxies, refined volume weighting) and security layers (per-event key rotation, expanded redaction including newer chains, stronger integrity, volume spike checks, and validation).

## Security Principles
Zero-trust: no hardcoded secrets, comprehensive redaction (exchanges, wallets, AI keys, L2/L3, modular DA, hardware, wallet connect, Hyperliquid/dYdX/Starknet), HMAC-Merkle audit logs with sequence integrity, rate limiting, circuit breakers, enhanced OHLC/volume validation, input sanitization.

Synthetic data default. Educational/research only.
