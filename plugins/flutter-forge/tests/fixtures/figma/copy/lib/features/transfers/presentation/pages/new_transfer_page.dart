class NewTransferPage {
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return Column(children: [
      Text(l10n.newTransferTitle),
      Text(l10n.transferEarnings(amount)),
      Text(l10n.transferFeeNote),
      FilledButton(onPressed: submit, child: Text(l10n.transferSubmit)),
    ]);
  }
}
