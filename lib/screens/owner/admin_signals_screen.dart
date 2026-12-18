import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import '../../theme.dart';
import '../../models/signal.dart';
import '../../services/firestore_service.dart';
import '../../widgets/common.dart';

/// Owner: broadcast a Buy/Sell signal to all members, and manage past ones.
class AdminSignalsScreen extends StatefulWidget {
  const AdminSignalsScreen({super.key});
  @override
  State<AdminSignalsScreen> createState() => _AdminSignalsScreenState();
}

class _AdminSignalsScreenState extends State<AdminSignalsScreen> {
  final _fs = FirestoreService();
  final _symbol = TextEditingController(text: 'XAUUSD');
  final _entry = TextEditingController();
  final _sl = TextEditingController();
  final _tp = TextEditingController();
  final _note = TextEditingController();
  String _side = 'BUY';
  final _df = DateFormat('MMM d, HH:mm');

  Future<void> _send() async {
    if (_symbol.text.isEmpty) {
      showError(context, 'Enter a symbol');
      return;
    }
    final s = Signal(
      id: '',
      symbol: _symbol.text.trim().toUpperCase(),
      side: _side,
      entry: double.tryParse(_entry.text),
      sl: double.tryParse(_sl.text),
      tp: double.tryParse(_tp.text),
      note: _note.text.trim(),
      createdAt: DateTime.now(),
    );
    await _fs.addSignal(s);
    _entry.clear();
    _sl.clear();
    _tp.clear();
    _note.clear();
    if (mounted) showOk(context, 'Signal sent to all members');
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Broadcast Signals')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          SectionCard(
            title: 'New signal',
            child: Column(
              children: [
                SegmentedButton<String>(
                  segments: const [
                    ButtonSegment(value: 'BUY', label: Text('BUY')),
                    ButtonSegment(value: 'SELL', label: Text('SELL')),
                  ],
                  selected: {_side},
                  onSelectionChanged: (s) =>
                      setState(() => _side = s.first),
                ),
                const SizedBox(height: 12),
                TextField(
                    controller: _symbol,
                    decoration:
                        const InputDecoration(labelText: 'Symbol')),
                const SizedBox(height: 10),
                Row(children: [
                  Expanded(
                      child: TextField(
                          controller: _entry,
                          keyboardType: TextInputType.number,
                          decoration: const InputDecoration(
                              labelText: 'Entry'))),
                  const SizedBox(width: 10),
                  Expanded(
                      child: TextField(
                          controller: _sl,
                          keyboardType: TextInputType.number,
                          decoration:
                              const InputDecoration(labelText: 'SL'))),
                  const SizedBox(width: 10),
                  Expanded(
                      child: TextField(
                          controller: _tp,
                          keyboardType: TextInputType.number,
                          decoration:
                              const InputDecoration(labelText: 'TP'))),
                ]),
                const SizedBox(height: 10),
                TextField(
                    controller: _note,
                    decoration: const InputDecoration(
                        labelText: 'Note (optional)')),
                const SizedBox(height: 14),
                SizedBox(
                  width: double.infinity,
                  child: ElevatedButton.icon(
                    onPressed: _send,
                    icon: const Icon(Icons.send),
                    label: const Text('Send to all members'),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 16),
          const Text('Recent signals',
              style: TextStyle(fontWeight: FontWeight.w700)),
          const SizedBox(height: 8),
          StreamBuilder<List<Signal>>(
            stream: _fs.watchSignals(limit: 20),
            builder: (context, snap) {
              final signals = snap.data ?? [];
              if (signals.isEmpty) {
                return const Padding(
                  padding: EdgeInsets.all(16),
                  child: Text('No signals yet',
                      style: TextStyle(color: AppColors.textMid)),
                );
              }
              return Column(
                children: [
                  for (final s in signals)
                    Card(
                      child: ListTile(
                        leading: StatusPill(s.side,
                            s.isBuy ? AppColors.green : AppColors.red),
                        title: Text('${s.symbol}  •  ${s.entry ?? "-"}'),
                        subtitle: Text(_df.format(s.createdAt),
                            style:
                                const TextStyle(color: AppColors.textLow)),
                        trailing: IconButton(
                          icon: const Icon(Icons.delete_outline,
                              color: AppColors.red),
                          onPressed: () => _fs.deleteSignal(s.id),
                        ),
                      ),
                    ),
                ],
              );
            },
          ),
        ],
      ),
    );
  }
}
