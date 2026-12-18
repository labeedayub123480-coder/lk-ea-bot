import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import '../../theme.dart';
import '../../models/app_user.dart';
import '../../services/bot_service.dart';
import '../../widgets/common.dart';

/// AI Chart Scanner — member uploads a chart screenshot, the server AI
/// returns a Buy/Sell bias with entry / SL / TP.
class ScannerScreen extends StatefulWidget {
  final AppUser user;
  const ScannerScreen({super.key, required this.user});
  @override
  State<ScannerScreen> createState() => _ScannerScreenState();
}

class _ScannerScreenState extends State<ScannerScreen> {
  final _bot = BotService();
  final _picker = ImagePicker();
  bool _busy = false;
  Map<String, dynamic>? _result;

  Future<void> _scan() async {
    final x = await _picker.pickImage(
        source: ImageSource.gallery, imageQuality: 85);
    if (x == null) return;
    setState(() {
      _busy = true;
      _result = null;
    });
    try {
      final bytes = await x.readAsBytes();
      final r = await _bot.scanChart(bytes);
      setState(() => _result = r);
    } catch (e) {
      if (mounted) showError(context, e);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('AI Chart Scanner')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          SectionCard(
            child: Column(
              children: [
                const Icon(Icons.radar, size: 48, color: AppColors.cyan),
                const SizedBox(height: 12),
                const Text('Upload a chart screenshot',
                    style: TextStyle(
                        fontSize: 16, fontWeight: FontWeight.w700)),
                const SizedBox(height: 6),
                const Text(
                    'The AI reads the chart and suggests a direction with '
                    'entry, stop-loss and take-profit.',
                    textAlign: TextAlign.center,
                    style: TextStyle(color: AppColors.textMid)),
                const SizedBox(height: 16),
                ElevatedButton.icon(
                  onPressed: _busy ? null : _scan,
                  icon: const Icon(Icons.upload),
                  label: Text(_busy ? 'Analyzing…' : 'Choose chart image'),
                ),
              ],
            ),
          ),
          const SizedBox(height: 16),
          if (_busy)
            const Center(
                child: Padding(
              padding: EdgeInsets.all(24),
              child: CircularProgressIndicator(color: AppColors.cyan),
            )),
          if (_result != null) _resultCard(_result!),
          const SizedBox(height: 16),
          const Text(
            'For education only. Always use a stop-loss. Not financial advice.',
            textAlign: TextAlign.center,
            style: TextStyle(color: AppColors.textLow, fontSize: 12),
          ),
        ],
      ),
    );
  }

  Widget _resultCard(Map<String, dynamic> r) {
    final side = (r['side'] ?? '—').toString().toUpperCase();
    final isBuy = side == 'BUY';
    final conf = r['confidence'];
    return SectionCard(
      title: 'Scan Result',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              StatusPill(side, isBuy ? AppColors.green : AppColors.red),
              const SizedBox(width: 10),
              if (conf != null)
                Text('Confidence: $conf%',
                    style: const TextStyle(color: AppColors.textMid)),
            ],
          ),
          const SizedBox(height: 14),
          _kv('Entry', r['entry']),
          _kv('Stop Loss', r['sl']),
          _kv('Take Profit', r['tp']),
          if (r['note'] != null) ...[
            const SizedBox(height: 10),
            Text(r['note'].toString(),
                style: const TextStyle(color: AppColors.textMid)),
          ],
        ],
      ),
    );
  }

  Widget _kv(String k, dynamic v) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 5),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Text(k, style: const TextStyle(color: AppColors.textMid)),
            Text(v?.toString() ?? '—',
                style: const TextStyle(fontWeight: FontWeight.w700)),
          ],
        ),
      );
}
