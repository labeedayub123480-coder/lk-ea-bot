import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';
import '../../theme.dart';
import '../../services/bot_service.dart';

const String kSupportWhatsApp = '923106000777';

/// AI support: checks the member's live robot status on the server and
/// answers in seconds. WhatsApp button for a human.
class SupportScreen extends StatefulWidget {
  const SupportScreen({super.key});
  @override
  State<SupportScreen> createState() => _SupportScreenState();
}

class _Msg {
  final String text;
  final bool me;
  _Msg(this.text, this.me);
}

class _SupportScreenState extends State<SupportScreen> {
  final _bot = BotService();
  final _ctrl = TextEditingController();
  final _scroll = ScrollController();
  final List<_Msg> _msgs = [
    _Msg('Assalam o Alaikum! Main LK EA BOT ka AI support hoon. Apna masla likhein — '
        'main aapka robot, broker aur account abhi check karke jawab deta hoon.', false),
  ];
  bool _busy = false;

  static const _quick = [
    'Robot trade nahi le raha',
    'Error aa raha hai',
    'Broker kaise link karun',
    'Deposit kitna chahiye',
    'Robot band kaise karun',
  ];

  Future<void> _send(String text) async {
    text = text.trim();
    if (text.isEmpty || _busy) return;
    setState(() {
      _msgs.add(_Msg(text, true));
      _busy = true;
      _ctrl.clear();
    });
    _toBottom();
    try {
      final r = await _bot.supportChat(text);
      _msgs.add(_Msg((r['reply'] ?? '').toString(), false));
    } catch (e) {
      _msgs.add(_Msg('Server se jawab nahi aaya. WhatsApp par rabta karein: +$kSupportWhatsApp', false));
    }
    if (mounted) setState(() => _busy = false);
    _toBottom();
  }

  void _toBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scroll.hasClients) {
        _scroll.animateTo(_scroll.position.maxScrollExtent,
            duration: const Duration(milliseconds: 250), curve: Curves.easeOut);
      }
    });
  }

  Future<void> _whatsapp() async {
    final uri = Uri.parse('https://wa.me/$kSupportWhatsApp?text=${Uri.encodeComponent('Assalam o Alaikum, LK EA BOT support chahiye')}');
    await launchUrl(uri, mode: LaunchMode.externalApplication);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Support')),
      body: Column(children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 4),
          child: SizedBox(
            width: double.infinity,
            child: FilledButton.icon(
              style: FilledButton.styleFrom(
                  backgroundColor: const Color(0xFF25D366),
                  foregroundColor: Colors.white,
                  padding: const EdgeInsets.symmetric(vertical: 14)),
              onPressed: _whatsapp,
              icon: const Icon(Icons.chat),
              label: const Text('WhatsApp: +92 310 6000777',
                  style: TextStyle(fontWeight: FontWeight.w700)),
            ),
          ),
        ),
        Expanded(
          child: ListView.builder(
            controller: _scroll,
            padding: const EdgeInsets.all(16),
            itemCount: _msgs.length + (_busy ? 1 : 0),
            itemBuilder: (_, i) {
              if (i == _msgs.length) {
                return const Align(
                  alignment: Alignment.centerLeft,
                  child: Padding(
                    padding: EdgeInsets.all(8),
                    child: Text('Check kar raha hoon…', style: TextStyle(color: AppColors.textMid)),
                  ),
                );
              }
              final m = _msgs[i];
              return Align(
                alignment: m.me ? Alignment.centerRight : Alignment.centerLeft,
                child: Container(
                  margin: const EdgeInsets.symmetric(vertical: 5),
                  padding: const EdgeInsets.all(12),
                  constraints: BoxConstraints(maxWidth: MediaQuery.of(context).size.width * 0.8),
                  decoration: BoxDecoration(
                    color: m.me ? AppColors.gold.withOpacity(0.18) : AppColors.navyCard,
                    border: Border.all(color: m.me ? AppColors.gold : AppColors.border),
                    borderRadius: BorderRadius.circular(14),
                  ),
                  child: SelectableText(m.text, style: const TextStyle(height: 1.4)),
                ),
              );
            },
          ),
        ),
        SizedBox(
          height: 44,
          child: ListView(
            scrollDirection: Axis.horizontal,
            padding: const EdgeInsets.symmetric(horizontal: 12),
            children: _quick
                .map((q) => Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 4),
                      child: ActionChip(label: Text(q), onPressed: () => _send(q)),
                    ))
                .toList(),
          ),
        ),
        SafeArea(
          top: false,
          child: Padding(
            padding: const EdgeInsets.fromLTRB(12, 6, 12, 10),
            child: Row(children: [
              Expanded(
                child: TextField(
                  controller: _ctrl,
                  minLines: 1,
                  maxLines: 4,
                  textInputAction: TextInputAction.send,
                  onSubmitted: _send,
                  decoration: const InputDecoration(hintText: 'Apna masla likhein…'),
                ),
              ),
              const SizedBox(width: 8),
              IconButton.filled(
                onPressed: _busy ? null : () => _send(_ctrl.text),
                icon: const Icon(Icons.send),
              ),
            ]),
          ),
        ),
      ]),
    );
  }
}
