"""Pre-registered rule-to-category map. Written on 29 Nov 2026 BEFORE any generated sample was analysed.

Order of precedence: explicit rule-ID overrides, then the tool's own grouping (Lint category, detekt rule set).
Rules that match nothing are counted as 'unmapped' and listed in every report; they are never dropped silently.
"""
import re
from pathlib import Path

# ---- Android Lint: explicit overrides -------------------------------------------------------
LINT_IDS = {
    "security": """HardcodedDebugMode SetJavaScriptEnabled ExportedService ExportedReceiver ExportedContentProvider ExportedPreferenceActivity
        TrustAllX509TrustManager AllowBackup UnsafeIntentLaunch UnspecifiedImmutableFlag InsecureBaseConfiguration UnsafeProtectedBroadcastReceiver
        AuthLeak SecureRandom GetInstance PackageManagerGetSignatures WorldReadableFiles WorldWriteableFiles SSLCertificateSocketFactoryGetInsecure
        SSLCertificateSocketFactoryCreateSocket BadHostnameVerifier UsesCleartextTraffic UnprotectedSMSBroadcastReceiver UnsafeImplicitIntentLaunch
        MutableImplicitPendingIntent HardcodedPassword DataExtractionRules UnsafeDynamicallyLoadedCode SetWorldReadable SetWorldWritable
        ExposedRootPath AcceptsUserCertificates IntentFilterExportedReceiver KnownPermissionError StartActivityAndCollapseDeprecated""",
    "permissions": """MissingPermission ScopedStorage PermissionImpliesUnsupportedHardware ProtectedPermissions ForegroundServicePermission
        ForegroundServiceType QueryAllPackagesPermission SystemPermissionTypo NotificationPermission CoarseFineLocation ExactAlarm
        ScheduleExactAlarm PermissionNamingConvention UnsupportedChromeOsHardware SelectedPhotoAccess QueryPermissionsNeeded
        ImpliedTouchscreenHardware RequiredSize MissingForegroundServiceTypeException InlinedApi NewApi""",
    "lifecycle_leaks": """StaticFieldLeak ViewModelConstructorInComposable RepeatOnLifecycleWrongUsage UnsafeRepeatOnLifecycleDetector
        FlowOperatorInvokedInComposition CoroutineCreationDuringComposition StateFlowValueCalledInComposition ProduceStateDoesNotAssignValue
        RememberReturnType UnrememberedMutableState UnrememberedGetBackStackEntry FragmentLiveDataObserve UnsafeLifecycleWhenUsage
        Wakelock WakelockTimeout NullSafeMutableLiveData FragmentBackPressedCallback FragmentAddMenuProvider ContextCastToActivity
        LocalContextConfigurationRead UnrememberedAnimatable RememberInComposition LifecycleAnnotationProcessorWithJava8 DiscouragedApi
        SourceLockedOrientationActivity""",
    "performance": """DrawAllocation Recycle ObsoleteSdkInt UnusedResources Overdraw VectorPath UseSparseArrays UseValueOf ViewHolder
        AutoboxingStateCreation AutoboxingStateValueProperty FrequentlyChangedStateReadInComposition ObsoleteLayoutParam
        NotifyDataSetChanged MergeRootFrame InefficientWeight NestedWeights DisableBaselineAlignment UselessParent UselessLeaf""",
    "accessibility": """ContentDescription LabelFor TouchTargetSizeCheck ClickableViewAccessibility KeyboardInaccessibleWidget
        GetContentDescriptionOverride AccessibilityFocus""",
    "compose": """ModifierParameter ComposableNaming ComposableModifierFactory ModifierFactoryUnreferencedReceiver ModifierFactoryExtensionFunction
        ReturnFromAwaitPointerEventScope MultipleAwaitPointerEventScopes UnnecessaryComposedModifier MutableCollectionMutableState
        OpaqueUnitKey ComposableLambdaParameterNaming ComposableLambdaParameterPosition ConfigurationScreenWidthHeight
        SuspiciousModifierThen ModifierNodeInspectableProperties UnusedMaterial3ScaffoldPaddingParameter UnusedMaterialScaffoldPaddingParameter
        UnusedCrossfadeTargetStateParameter UnusedContentLambdaTargetStateParameter UnusedBoxWithConstraintsScope""",
    "dependencies": """GradleDependency NewerVersionAvailable GradleCompatible GradleDynamicVersion GradlePath UseTomlInstead KtxExtensionAvailable
        SimilarGradleDependency GradleDeprecated GradleDeprecatedConfiguration RedundantLabel DuplicatePlatformClasses
        ChromeOsAbiSupport BomWithoutPlatform CredentialDependency JavaPluginLanguageLevel""",
    "harness": "OldTargetApi AndroidGradlePluginVersion ExpiredTargetSdkVersion MissingApplicationIcon MonochromeLauncherIcon",
    "i18n": "HardcodedText SetTextI18n RtlHardcoded RtlEnabled RtlSymmetry DefaultLocale SimpleDateFormat",
    "style": "Typos TypographyEllipsis TypographyDashes IconMissingDensityFolder IconDensities IconLocation IconDuplicates UnusedIds",
}
LINT_MAP = {rid: cat for cat, ids in LINT_IDS.items() for rid in ids.split()}
LINT_CATEGORY_FALLBACK = [("Security", "security"), ("Performance", "performance"), ("Accessibility", "accessibility"),
                          ("Internationalization", "i18n"), ("Usability:Typography", "style"), ("Usability:Icons", "style"),
                          ("Usability", "usability"), ("Interoperability", "style"), ("Productivity", "code_smells"),
                          ("Correctness", "correctness")]

# ---- detekt: rule-set grouping, read from the frozen config, plus overrides ------------------
DETEKT_RULESET_CATEGORY = {"complexity": "code_smells", "coroutines": "lifecycle_leaks", "empty-blocks": "code_smells",
                           "exceptions": "code_smells", "performance": "performance", "potential-bugs": "correctness",
                           "style": "code_smells", "naming": "style", "comments": "style", "Compose": "compose"}
DETEKT_OVERRIDES = {"MaxLineLength": "style", "WildcardImport": "style", "NewLineAtEndOfFile": "style", "TrailingWhitespace": "style",
                    "UnusedImports": "style", "SpacingBetweenPackageAndImports": "style", "UnnecessaryParentheses": "style",
                    "OptionalUnit": "style", "TrailingCommaOnCallSite": "style", "TrailingCommaOnDeclarationSite": "style",
                    "GlobalCoroutineUsage": "lifecycle_leaks", "InjectDispatcher": "lifecycle_leaks"}

# Categories excluded from the "actionable" count (formatting, naming, outdated library versions, harness-induced).
ACTIONABLE_EXCLUDED = {"style", "dependencies", "harness"}

_RULESET = {}
def _load_rulesets():
    cfg = Path(__file__).resolve().parent.parent / "rules/detekt-config.yml"
    current = None
    for line in cfg.read_text().splitlines():
        m = re.match(r'^([A-Za-z][\w-]*):\s*$', line)
        if m: current = m.group(1); continue
        m = re.match(r'^  ([A-Z]\w+):\s*$', line)
        if m and current: _RULESET[m.group(1)] = current
_load_rulesets()


def lint_category(rule_id, lint_cat):
    if rule_id in LINT_MAP: return LINT_MAP[rule_id]
    for prefix, cat in LINT_CATEGORY_FALLBACK:
        if (lint_cat or "").startswith(prefix): return cat
    return "unmapped"


def detekt_category(rule_id):
    if rule_id in DETEKT_OVERRIDES: return DETEKT_OVERRIDES[rule_id]
    rs = _RULESET.get(rule_id)
    return DETEKT_RULESET_CATEGORY.get(rs, "unmapped") if rs else "unmapped"
