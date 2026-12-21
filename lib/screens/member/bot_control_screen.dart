import 'package:flutter/material.dart';
import '../../theme.dart';
import '../../config.dart';
import '../../models/app_user.dart';
import '../../models/bot_state.dart';
import '../../services/firestore_service.dart';
import '../../services/bot_service.dart';
import '../../widgets/common.dart';
import 'subscription_screen.dart';

class BotControlScreen extends StatefulWidget {
  final AppUser user;
  const BotControlScreen({super.key, required this.user});
  @override
  State<BotControlScreen> createState() => _BotControlScreenState();
}

class _BotControlScreenState extends State<BotControlScreen> {
  final _fs = FirestoreService();
  final _bot = BotService();
  bool _busy = false;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Trading Robot')),
      body: StreamBuilder<BotState>(
        stream: _fs.watchBot(widget.user.uid),
        builder: (context, snap) {
          final b = snap.data ?? BotState.empty();
          if (!widget.user.isActive) {
            return _locked(context);
          }
          return ListView(
            padding: const EdgeInsets.all(16),
            children: [
              _powerCard(b),
              const SizedBox(height: 16),
              if (_isOwner) ...[
                _ownerAccountsCard(b),
                const SizedBox(height: 16),
                _ownerGridInfo(),
                const SizedBox(height: 16),
              ] else ...[
                _brokerCard(b),
                const SizedBox(height: 16),
                _modeCard(b),
                const SizedBox(height: 16),
                _riskCard(b),
                const SizedBox(height: 16),
              ],
              _trailingCard(b),
              const SizedBox(height: 16),
              _emergencyCard(),
            ],
          );
        },
      ),
    );
  }

  Widget _locked(BuildContext context) => Center(
        child: Padding(
          padding: const EdgeInsets.all(32),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(Icons.lock_outline,
                  size: 56, color: AppColors.textMid),
              const SizedBox(height: 16),
              const Text('Membership required',
                  style: TextStyle(
                      fontSize: 18, fontWeight: FontWeight.w700)),
              const SizedBox(height: 8),
              const Text(
                  'Turn the robot on with a Monthly or Quarterly plan.',
                  textAlign: TextAlign.center,
                  style: TextStyle(color: AppColors.textMid)),
              const SizedBox(height: 20),
              ElevatedButton(
                onPressed: () => Navigator.push(
                  context,
                  MaterialPageRoute(
                      builder: (_) =>
                          SubscriptionScreen(user: widget.user)),
                ),
                child: const Text('See Plans'),
              ),
            ],
          ),
        ),
      );

  Widget _powerCard(BotState b) {
    final on = b.enabled;
    return SectionCard(
      child: Row(
        children: [
          Container(
            width: 54,
            height: 54,
            decoration: BoxDecoration(
              color: (on ? AppColors.green : AppColors.textLow)
                  .withOpacity(0.15),
              shape: BoxShape.circle,
            ),
            child: Icon(Icons.power_settings_new,
                color: on ? AppColors.green : AppColors.textLow, size: 28),
          ),
          const SizedBox(width: 16),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(on ? 'Robot is running 24/7' : 'Robot is off',
                    style: const TextStyle(
                        fontSize: 16, fontWeight: FontWeight.w700)),
                const SizedBox(height: 2),
                Text(
                    b.connection == 'connected'
                        ? 'Trading on ${b.symbol} • ${b.mode.label}'
                        : 'Connect your broker first',
                    style: const TextStyle(color: AppColors.textMid)),
              ],
            ),
          ),
          Switch(
            value: on,
            activeColor: AppColors.green,
            onChanged: _busy
                ? null
                : (v) => v ? _start(b) : _stop(),
          ),
        ],
      ),
    );
  }

  bool get _isOwner => widget.user.plan == 'owner';

  Widget _ownerGridInfo() => const SectionCard(
        title: 'EURUSD Robot (D1 + H4)',
        child: Text(
          'Sirf EURUSD. 10 saal ke backtest me ~94% win rate. '
          'Har trade ke saath TP + SL. Hafte me ~1 trade (sirf achha setup). '
          '0.01 lot har \$300 par, \$100 se kam balance par trade nahi. '
          'USD/EUR news se 5 min pehle/baad pause.',
          style: TextStyle(color: AppColors.textMid, height: 1.4),
        ),
      );

  Widget _ownerAccountsCard(BotState b) {
    return SectionCard(
      title: 'My Broker Accounts',
      child: StreamBuilder<List<Map<String, dynamic>>>(
        stream: _fs.watchAccounts(widget.user.uid),
        builder: (context, snap) {
          final accs = snap.data ?? [];
          return Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              if (accs.isEmpty)
                const Padding(
                  padding: EdgeInsets.only(bottom: 8),
                  child: Text('Abhi koi account nahi — neeche Add dabayein.',
                      style: TextStyle(color: AppColors.textMid)),
                ),
              ...accs.map((a) {
                final ok = (a['connection'] ?? '') == 'connected';
                final bal = (a['balance'] as num?)?.toDouble();
                final pnl = (a['todayPnl'] as num?)?.toDouble() ?? 0;
                return Container(
                  margin: const EdgeInsets.only(bottom: 10),
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: AppColors.navyElevated,
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(color: ok ? AppColors.green.withOpacity(0.5) : AppColors.border),
                  ),
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Row(children: [
                      Expanded(
                        child: Text('#${a['login'] ?? ''}  •  ${a['server'] ?? ''}',
                            style: const TextStyle(fontWeight: FontWeight.w700)),
                      ),
                      StatusPill(ok ? 'Connected' : (a['connection'] ?? '—').toString(),
                          ok ? AppColors.green : AppColors.red),
                      IconButton(
                        tooltip: 'Remove',
                        icon: const Icon(Icons.delete_outline, color: AppColors.red),
                        onPressed: _busy ? null : () => _removeAccount(a),
                      ),
                    ]),
                    Text(
                      'Balance ${bal == null ? '—' : '\$${bal.toStringAsFixed(2)}'}   '
                      'Aaj ${pnl >= 0 ? '+' : ''}\$${pnl.toStringAsFixed(2)}   '
                      'Trades ${a['openTrades'] ?? 0}',
                      style: const TextStyle(color: AppColors.textMid, fontSize: 13),
                    ),
                    if ((a['lastMessage'] ?? '').toString().isNotEmpty)
                      Padding(
                        padding: const EdgeInsets.only(top: 4),
                        child: Text(a['lastMessage'].toString(),
                            style: const TextStyle(color: AppColors.textLow, fontSize: 12)),
                      ),
                  ]),
                );
              }),
              const SizedBox(height: 4),
              OutlinedButton.icon(
                style: OutlinedButton.styleFrom(
                  foregroundColor: AppColors.cyan,
                  side: const BorderSide(color: AppColors.cyan),
                ),
                icon: const Icon(Icons.add),
                label: const Text('Add broker account'),
                onPressed: _busy ? null : () => _linkBroker(BotState.empty()),
              ),
              const SizedBox(height: 6),
              const Text('Aap jitne chahein accounts add kar sakte hain — Robot ON ho to naya account foran chal padta hai.',
                  style: TextStyle(color: AppColors.textLow, fontSize: 12)),
            ],
          );
        },
      ),
    );
  }

  Future<void> _removeAccount(Map<String, dynamic> a) async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (_) => AlertDialog(
        backgroundColor: AppColors.navyCard,
        title: const Text('Remove account?'),
        content: Text('#${a['login'] ?? ''} par robot band ho jayega aur account list se hat jayega. Khuli trades khud band nahi hongi.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(context, true), child: const Text('Remove')),
        ],
      ),
    );
    if (ok != true) return;
    setState(() => _busy = true);
    try {
      await _bot.removeAccount(a['id'].toString());
      if (mounted) showOk(context, 'Account removed');
    } catch (e) {
      if (mounted) showError(context, e);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Widget _brokerCard(BotState b) {
    final connected = b.connection == 'connected';
    return SectionCard(
      title: 'Broker Account',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                  b.brokerLogin.isEmpty
                      ? 'Not linked'
                      : '${b.brokerServer} • #${b.brokerLogin}',
                  style: const TextStyle(color: AppColors.textMid)),
              StatusPill(connected ? 'Linked' : 'Link',
                  connected ? AppColors.green : AppColors.gold),
            ],
          ),
          const SizedBox(height: 12),
          OutlinedButton.icon(
            style: OutlinedButton.styleFrom(
              foregroundColor: AppColors.cyan,
              side: const BorderSide(color: AppColors.cyan),
            ),
            icon: const Icon(Icons.link),
            label: Text(connected ? 'Re-link account' : 'Link broker account'),
            onPressed: _busy ? null : () => _linkBroker(b),
          ),
          const SizedBox(height: 8),
          Text(
            'Any MT4/MT5 broker. Minimum deposit \$${AppConfig.minDepositUsd} '
            'to run the robot. Your password is sent securely to the trading '
            'server and is never stored on your phone.',
            style: const TextStyle(color: AppColors.textLow, fontSize: 12),
          ),
        ],
      ),
    );
  }

  Widget _modeCard(BotState b) {
    return SectionCard(
      title: 'Strategy Mode',
      child: Column(
        children: [
          for (final m in BotMode.values)
            RadioListTile<BotMode>(
              value: m,
              groupValue: b.mode,
              activeColor: AppColors.gold,
              contentPadding: EdgeInsets.zero,
              title: Text(m.label,
                  style: const TextStyle(fontWeight: FontWeight.w700)),
              subtitle: Text(m.desc,
                  style: const TextStyle(
                      color: AppColors.textMid, fontSize: 12)),
              onChanged: _busy
                  ? null
                  : (v) => _save(b, mode: v),
            ),
        ],
      ),
    );
  }

  Widget _riskCard(BotState b) {
    return SectionCard(
      title: 'Risk per Trade',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              const Text('Lot size auto-calculated from balance',
                  style: TextStyle(color: AppColors.textMid, fontSize: 12)),
              Text('${b.riskPercent.toStringAsFixed(1)} %',
                  style: const TextStyle(
                      color: AppColors.gold, fontWeight: FontWeight.w800)),
            ],
          ),
          Slider(
            value: b.riskPercent.clamp(0.1, AppConfig.maxRiskPercent),
            min: 0.1,
            max: AppConfig.maxRiskPercent,
            divisions: 29,
            activeColor: AppColors.gold,
            label: '${b.riskPercent.toStringAsFixed(1)}%',
            onChanged: _busy
                ? null
                : (v) => _save(b, risk: double.parse(v.toStringAsFixed(1))),
          ),
          const Text(
            'Lower % = safer. The robot stops for the day after +10% profit '
            'or -5% loss.',
            style: TextStyle(color: AppColors.textLow, fontSize: 12),
          ),
        ],
      ),
    );
  }

  Widget _trailingCard(BotState b) {
    return SectionCard(
      title: 'Trailing Stop',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SwitchListTile(
            value: b.trailingStop,
            activeColor: AppColors.green,
            contentPadding: EdgeInsets.zero,
            title: const Text('SL follows the profit',
                style: TextStyle(fontWeight: FontWeight.w700)),
            subtitle: const Text(
                'As the trade moves into profit, the stop-loss moves up '
                'behind it to lock in gains. Never moves backward.',
                style: TextStyle(color: AppColors.textMid, fontSize: 12)),
            onChanged: _busy ? null : (v) => _save(b, trailing: v),
          ),
          const Text(
            'Works best in Scalping mode on fast markets like US30 / USTEC.',
            style: TextStyle(color: AppColors.textLow, fontSize: 12),
          ),
        ],
      ),
    );
  }

  Widget _emergencyCard() {
    return SectionCard(
      child: Row(
        children: [
          const Expanded(
            child: Text(
              'Emergency Stop\nCloses all open trades and turns the robot off.',
              style: TextStyle(color: AppColors.textMid, fontSize: 13),
            ),
          ),
          ElevatedButton(
            style: ElevatedButton.styleFrom(
                backgroundColor: AppColors.red,
                foregroundColor: Colors.white),
            onPressed: _busy ? null : _panic,
            child: const Text('STOP'),
          ),
        ],
      ),
    );
  }

  // ---- actions ----
  Future<void> _save(BotState b,
      {BotMode? mode, double? risk, bool? trailing}) async {
    final next = BotState(
      enabled: b.enabled,
      mode: mode ?? b.mode,
      riskPercent: risk ?? b.riskPercent,
      trailingStop: trailing ?? b.trailingStop,
      symbol: b.symbol,
      brokerServer: b.brokerServer,
      brokerLogin: b.brokerLogin,
      connection: b.connection,
    );
    await _fs.saveBotSettings(widget.user.uid, next);
    if (b.enabled) {
      try {
        await _bot.start(next);
      } catch (e) {
        if (mounted) showError(context, e);
      }
    }
  }

  Future<void> _start(BotState b) async {
    if (b.connection != 'connected') {
      showError(context, 'Link your broker account first');
      return;
    }
    setState(() => _busy = true);
    try {
      if (!_isOwner) await _fs.saveBotSettings(
          widget.user.uid,
          BotState(
            enabled: true,
            mode: b.mode,
            riskPercent: b.riskPercent,
            trailingStop: b.trailingStop,
            symbol: b.symbol,
            brokerServer: b.brokerServer,
            brokerLogin: b.brokerLogin,
            connection: b.connection,
          ));
      await _bot.start(b);
      if (mounted) showOk(context, 'Robot started');
    } catch (e) {
      if (mounted) showError(context, e);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _stop() async {
    setState(() => _busy = true);
    try {
      await _bot.stop();
      if (mounted) showOk(context, 'Robot stopped');
    } catch (e) {
      if (mounted) showError(context, e);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _panic() async {
    setState(() => _busy = true);
    try {
      await _bot.emergencyStop();
      if (mounted) showOk(context, 'All trades closed, robot off');
    } catch (e) {
      if (mounted) showError(context, e);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _linkBroker(BotState b) async {
    final result = await showModalBottomSheet<_BrokerForm>(
      context: context,
      isScrollControlled: true,
      backgroundColor: AppColors.navyCard,
      builder: (_) => _BrokerSheet(initial: b),
    );
    if (result == null) return;
    setState(() => _busy = true);
    try {
      await _fs.saveBotSettings(
          widget.user.uid,
          BotState(
            enabled: b.enabled,
            mode: b.mode,
            riskPercent: b.riskPercent,
            trailingStop: b.trailingStop,
            symbol: result.symbol,
            brokerServer: result.server,
            brokerLogin: result.login,
            connection: 'connecting',
          ));
      await _bot.connectBroker(
        brokerServer: result.server,
        login: result.login,
        password: result.password,
        platform: result.platform,
      );
      if (mounted) showOk(context, 'Broker linked');
    } catch (e) {
      if (mounted) showError(context, e);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }
}

class _BrokerForm {
  final String server, login, password, platform, symbol;
  _BrokerForm(this.server, this.login, this.password, this.platform,
      this.symbol);
}

class _BrokerSheet extends StatefulWidget {
  final BotState initial;
  const _BrokerSheet({required this.initial});
  @override
  State<_BrokerSheet> createState() => _BrokerSheetState();
}

class _BrokerSheetState extends State<_BrokerSheet> {
  late final _server = TextEditingController(text: widget.initial.brokerServer);
  late final _login = TextEditingController(text: widget.initial.brokerLogin);
  final _pass = TextEditingController();
  late final _symbol = TextEditingController(text: widget.initial.symbol);
  String _platform = 'mt5';

  @override
  Widget build(BuildContext context) {
    final bottom = MediaQuery.of(context).viewInsets.bottom;
    return Padding(
      padding: EdgeInsets.fromLTRB(20, 20, 20, bottom + 20),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const Text('Link Broker Account',
              style: TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
          const SizedBox(height: 4),
          const Text('Works with any MT4 / MT5 broker.',
              style: TextStyle(color: AppColors.textMid)),
          const SizedBox(height: 16),
          SegmentedButton<String>(
            segments: const [
              ButtonSegment(value: 'mt5', label: Text('MT5')),
              ButtonSegment(value: 'mt4', label: Text('MT4')),
            ],
            selected: {_platform},
            onSelectionChanged: (s) => setState(() => _platform = s.first),
          ),
          const SizedBox(height: 14),
          TextField(
              controller: _server,
              decoration: const InputDecoration(
                  labelText: 'Broker server (e.g. Exness-MT5Real8)')),
          const SizedBox(height: 12),
          TextField(
              controller: _login,
              keyboardType: TextInputType.number,
              decoration:
                  const InputDecoration(labelText: 'Account number (login)')),
          const SizedBox(height: 12),
          TextField(
              controller: _pass,
              obscureText: true,
              decoration: const InputDecoration(
                  labelText: 'Investor or master password')),
          const SizedBox(height: 12),
          TextField(
              controller: _symbol,
              decoration:
                  const InputDecoration(labelText: 'Symbol (e.g. XAUUSD)')),
          const SizedBox(height: 20),
          ElevatedButton(
            onPressed: () {
              if (_server.text.isEmpty ||
                  _login.text.isEmpty ||
                  _pass.text.isEmpty) {
                showError(context, 'Fill server, login and password');
                return;
              }
              Navigator.pop(
                context,
                _BrokerForm(_server.text.trim(), _login.text.trim(),
                    _pass.text, _platform, _symbol.text.trim().isEmpty
                        ? 'XAUUSD'
                        : _symbol.text.trim().toUpperCase()),
              );
            },
            child: const Text('Connect'),
          ),
          const SizedBox(height: 8),
          const Text(
            'Tip: use the broker\'s read+trade password. Your password is '
            'encrypted on the server and never saved on this phone.',
            style: TextStyle(color: AppColors.textLow, fontSize: 12),
          ),
        ],
      ),
    );
  }
}
