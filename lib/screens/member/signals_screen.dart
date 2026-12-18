import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import '../../theme.dart';
import '../../models/signal.dart';
import '../../services/firestore_service.dart';
import '../../widgets/common.dart';

class SignalsScreen extends StatelessWidget {
  const SignalsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final fs = FirestoreService();
    final df = DateFormat('MMM d, HH:mm');
    return Scaffold(
      appBar: AppBar(title: const Text('Signals')),
      body: StreamBuilder<List<Signal>>(
        stream: fs.watchSignals(),
        builder: (context, snap) {
          if (!snap.hasData) {
            return const Center(child: CircularProgressIndicator());
          }
          final signals = snap.data!;
          if (signals.isEmpty) {
            return const Center(
              child: Text('No signals yet.',
                  style: TextStyle(color: AppColors.textMid)),
            );
          }
          return ListView.separated(
            padding: const EdgeInsets.all(16),
            itemCount: signals.length,
            separatorBuilder: (_, __) => const SizedBox(height: 12),
            itemBuilder: (_, i) {
              final s = signals[i];
              return SectionCard(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Row(children: [
                          Text(s.symbol,
                              style: const TextStyle(
                                  fontSize: 16,
                                  fontWeight: FontWeight.w800)),
                          const SizedBox(width: 10),
                          StatusPill(s.side.toUpperCase(),
                              s.isBuy ? AppColors.green : AppColors.red),
                        ]),
                        Text(df.format(s.createdAt),
                            style: const TextStyle(
                                color: AppColors.textLow, fontSize: 12)),
                      ],
                    ),
                    const SizedBox(height: 12),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Metric('Entry', s.entry?.toString() ?? '—'),
                        Metric('SL', s.sl?.toString() ?? '—',
                            valueColor: AppColors.red),
                        Metric('TP', s.tp?.toString() ?? '—',
                            valueColor: AppColors.green),
                      ],
                    ),
                    if (s.note.isNotEmpty) ...[
                      const SizedBox(height: 10),
                      Text(s.note,
                          style:
                              const TextStyle(color: AppColors.textMid)),
                    ],
                  ],
                ),
              );
            },
          );
        },
      ),
    );
  }
}
