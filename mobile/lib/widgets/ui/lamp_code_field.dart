import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../../core/constants/palette.dart';
import '../../core/constants/typography.dart';
import '../../core/l10n/digits.dart';
import '../../core/state/app_config.dart';
import '../../l10n/app_localizations.dart';

/// Banglalink's codes have 6 digits.
const codeLength = 6;

/// A 6-digit code from Banglalink, typed with English or Bangla digits.
class LampCodeField extends StatelessWidget {
  const LampCodeField({super.key, required this.controller, required this.label, this.onSubmitted});

  final TextEditingController controller;
  final String label;
  final ValueChanged<String>? onSubmitted;

  @override
  Widget build(BuildContext context) => TextField(
    controller: controller,
    keyboardType: TextInputType.number,
    maxLength: codeLength,
    autofillHints: const [AutofillHints.oneTimeCode],
    inputFormatters: [FilteringTextInputFormatter.allow(RegExp('[0-9০-৯]'))],
    style: LaMPType.monoBody,
    decoration: InputDecoration(labelText: label, counterText: ''),
    onSubmitted: onSubmitted,
  );
}

/// The code in English digits, or null if it isn't 6 digits.
String? readCode(String typed) {
  final s = enDigits(typed.trim());
  return RegExp(r'^\d{6}$').hasMatch(s) ? s : null;
}

/// In test mode (the server runs the Applink mock) the code is always the same:
/// one grey line under a code field says which, so a judge or tester knows what
/// to type. Nothing at all with real Applink, or before the server has said.
class LampTestCodeHint extends StatefulWidget {
  const LampTestCodeHint({super.key});

  @override
  State<LampTestCodeHint> createState() => _LampTestCodeHintState();
}

class _LampTestCodeHintState extends State<LampTestCodeHint> {
  @override
  void initState() {
    super.initState();
    // The launch read may have failed while the server woke up: try again now.
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) Provider.of<AppConfigController?>(context, listen: false)?.ensureRead();
    });
  }

  @override
  Widget build(BuildContext context) {
    final code = Provider.of<AppConfigController?>(context)?.testCode;
    if (code == null) return const SizedBox.shrink();
    return Padding(
      padding: const EdgeInsets.only(top: 6),
      child: Text(
        L10n.of(context).testCodeHint(code),
        key: const ValueKey('test-code-hint'),
        style: LaMPType.caption.copyWith(color: context.lamp.inkMuted),
      ),
    );
  }
}
