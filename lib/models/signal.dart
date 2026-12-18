import 'package:cloud_firestore/cloud_firestore.dart';

/// A trade signal broadcast by the owner (or the AI engine), stored at
/// /signals/{id}. Shown to members in the Signals feed and via push.
class Signal {
  final String id;
  final String symbol;
  final String side; // 'BUY' | 'SELL'
  final double? entry;
  final double? sl;
  final double? tp;
  final String note;
  final DateTime createdAt;

  Signal({
    required this.id,
    required this.symbol,
    required this.side,
    required this.entry,
    required this.sl,
    required this.tp,
    required this.note,
    required this.createdAt,
  });

  bool get isBuy => side.toUpperCase() == 'BUY';

  factory Signal.fromDoc(String id, Map<String, dynamic> d) => Signal(
        id: id,
        symbol: (d['symbol'] ?? '') as String,
        side: (d['side'] ?? 'BUY') as String,
        entry: (d['entry'] as num?)?.toDouble(),
        sl: (d['sl'] as num?)?.toDouble(),
        tp: (d['tp'] as num?)?.toDouble(),
        note: (d['note'] ?? '') as String,
        createdAt: d['createdAt'] is Timestamp
            ? (d['createdAt'] as Timestamp).toDate()
            : DateTime.now(),
      );

  Map<String, dynamic> toDoc() => {
        'symbol': symbol,
        'side': side,
        'entry': entry,
        'sl': sl,
        'tp': tp,
        'note': note,
        'createdAt': Timestamp.fromDate(createdAt),
      };
}
