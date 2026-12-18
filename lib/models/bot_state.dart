import 'package:cloud_firestore/cloud_firestore.dart';

enum BotMode { scalping, sniper }

extension BotModeX on BotMode {
  String get id => this == BotMode.scalping ? 'scalping' : 'sniper';
  String get label => this == BotMode.scalping ? 'Scalping' : 'Sniper';
  String get desc => this == BotMode.scalping
      ? 'Fast, many small trades. More activity, tighter targets.'
      : 'Patient, high-confidence entries only. Fewer trades, bigger R:R.';
  static BotMode fromId(String? s) =>
      s == 'sniper' ? BotMode.sniper : BotMode.scalping;
}

/// Per-user bot configuration + live status, stored at /bots/{uid}.
/// The broker PASSWORD is never stored here — it goes straight to the
/// server bridge over HTTPS and is kept encrypted server-side only.
class BotState {
  final bool enabled;
  final BotMode mode;
  final double riskPercent;
  final bool trailingStop; // SL follows price as the trade profits
  final String symbol; // e.g. XAUUSD
  final String brokerServer; // e.g. Exness-MT5Real8
  final String brokerLogin; // account number (not secret)
  final String connection; // 'disconnected' | 'connecting' | 'connected' | 'error'
  final double? balance;
  final double? equity;
  final double? todayPnl;
  final int openTrades;
  final String? lastMessage;
  final DateTime? updatedAt;

  BotState({
    required this.enabled,
    required this.mode,
    required this.riskPercent,
    this.trailingStop = true,
    required this.symbol,
    required this.brokerServer,
    required this.brokerLogin,
    required this.connection,
    this.balance,
    this.equity,
    this.todayPnl,
    this.openTrades = 0,
    this.lastMessage,
    this.updatedAt,
  });

  factory BotState.empty() => BotState(
        enabled: false,
        mode: BotMode.scalping,
        riskPercent: 1.0,
        trailingStop: true,
        symbol: 'XAUUSD',
        brokerServer: '',
        brokerLogin: '',
        connection: 'disconnected',
      );

  factory BotState.fromDoc(Map<String, dynamic> d) {
    return BotState(
      enabled: (d['enabled'] ?? false) as bool,
      mode: BotModeX.fromId(d['mode'] as String?),
      riskPercent: (d['riskPercent'] ?? 1.0).toDouble(),
      trailingStop: (d['trailingStop'] ?? true) as bool,
      symbol: (d['symbol'] ?? 'XAUUSD') as String,
      brokerServer: (d['brokerServer'] ?? '') as String,
      brokerLogin: (d['brokerLogin'] ?? '') as String,
      connection: (d['connection'] ?? 'disconnected') as String,
      balance: (d['balance'] as num?)?.toDouble(),
      equity: (d['equity'] as num?)?.toDouble(),
      todayPnl: (d['todayPnl'] as num?)?.toDouble(),
      openTrades: (d['openTrades'] ?? 0) as int,
      lastMessage: d['lastMessage'] as String?,
      updatedAt: d['updatedAt'] is Timestamp
          ? (d['updatedAt'] as Timestamp).toDate()
          : null,
    );
  }

  Map<String, dynamic> toSettings() => {
        'enabled': enabled,
        'mode': mode.id,
        'riskPercent': riskPercent,
        'trailingStop': trailingStop,
        'symbol': symbol,
        'brokerServer': brokerServer,
        'brokerLogin': brokerLogin,
      };
}
