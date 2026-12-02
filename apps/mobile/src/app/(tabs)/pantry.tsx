import { useRouter } from 'expo-router';
import { useMemo, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Chip } from '@/components/chip';
import { useTabBarClearance } from '@/components/floating-tab-bar';
import { PlusIcon } from '@/components/icons';
import { RiseIn } from '@/components/rise-in';
import { en } from '@/copy/en';
import { pantry as initialPantry, type MockPantryItem } from '@/data/mock';
import {
  ALL_CATEGORY,
  badgeKind,
  categoryNames,
  filterByCategory,
  formatQty,
  isUseSoon,
  nextQty,
  type PantryBadgeKind,
} from '@/lib/pantry';
import { cardShadow, colors, fonts, radius, roles, spacing, text } from '@/theme';

const copy = en.pantry;

function badgeText(kind: PantryBadgeKind, item: MockPantryItem): string {
  if (kind === 'out') return copy.outOfStock;
  if (item.expiresInDays === undefined) return copy.longLife;
  return copy.useIn(item.expiresInDays);
}

/**
 * My Pantry (prototype Pantry.dc.html, brief screen 4): category chips, rows with a quantity
 * stepper, expiry badges that say the state in words, and an "Add item" button above the tab bar.
 * Mock data and local state until the pantry API exists (J07). No hero photo: photo licences are open (D11).
 */
export default function Pantry() {
  const router = useRouter();
  const clearance = useTabBarClearance();
  const [category, setCategory] = useState<string>(ALL_CATEGORY);
  const [quantities, setQuantities] = useState<Record<string, number>>(() =>
    Object.fromEntries(initialPantry.map((item) => [item.id, item.qty])),
  );

  const categories = useMemo(() => categoryNames(initialPantry), []);
  const visible = filterByCategory(initialPantry, category);
  const soonCount = initialPantry.filter(isUseSoon).length;

  const change = (item: MockPantryItem, direction: 1 | -1) =>
    setQuantities((prev) => ({ ...prev, [item.id]: nextQty(prev[item.id] ?? item.qty, item.step, direction) }));

  return (
    <SafeAreaView style={styles.safe} edges={[]}>
      <ScrollView
        contentContainerStyle={{ paddingBottom: clearance + 74 }}
        showsVerticalScrollIndicator={false}
      >
        <RiseIn index={0}>
          <SafeAreaView edges={['top']} style={styles.header}>
            <View style={styles.headerInner}>
              <Text style={styles.count}>{copy.summary(initialPantry.length, soonCount)}</Text>
              <Text accessibilityRole="header" style={styles.title}>
                {copy.title}
              </Text>
            </View>
          </SafeAreaView>
        </RiseIn>

        <RiseIn index={1}>
          <ScrollView
            horizontal
            showsHorizontalScrollIndicator={false}
            accessibilityLabel={copy.categories}
            contentContainerStyle={styles.chips}
          >
            {categories.map((label) => (
              <Chip key={label} label={label} selected={label === category} onPress={() => setCategory(label)} />
            ))}
          </ScrollView>
        </RiseIn>

        <View accessibilityLabel={copy.list} style={styles.list}>
          {visible.length === 0 ? (
            <View style={styles.empty}>
              <Text accessibilityRole="header" style={text.sectionTitle}>
                {copy.emptyTitle}
              </Text>
              <Text style={[text.bodySecondary, styles.emptyBody]}>{copy.emptyBody}</Text>
            </View>
          ) : (
            visible.map((item, i) => {
              const qty = quantities[item.id] ?? item.qty;
              const kind = badgeKind(item, qty);
              const qtyText = formatQty(item, qty);
              return (
                <RiseIn key={item.id} index={2 + Math.min(i, 5)}>
                  <View style={[styles.row, kind === 'out' && styles.rowOut]}>
                    <View accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={styles.initial}>
                      <Text style={styles.initialText}>{item.name.charAt(0)}</Text>
                    </View>
                    <View style={styles.rowBody}>
                      <Text style={text.cardTitle}>{item.name}</Text>
                      <View style={styles.meta}>
                        <Text style={text.caption}>{item.category}</Text>
                        <View style={[styles.badge, badgeStyles[kind].box]}>
                          <Text style={[styles.badgeText, badgeStyles[kind].label]}>{badgeText(kind, item)}</Text>
                        </View>
                      </View>
                    </View>
                    <View style={styles.stepper}>
                      <Pressable
                        accessibilityRole="button"
                        accessibilityLabel={copy.less(item.name)}
                        disabled={qty === 0}
                        onPress={() => change(item, -1)}
                        style={({ pressed }) => [styles.stepMinus, qty === 0 && styles.stepDisabled, pressed && styles.pressed]}
                      >
                        <Text style={styles.stepMinusText}>−</Text>
                      </Pressable>
                      <Text
                        accessibilityLiveRegion="polite"
                        accessibilityLabel={copy.quantity(item.name, qtyText)}
                        style={styles.qty}
                      >
                        {qtyText}
                      </Text>
                      <Pressable
                        accessibilityRole="button"
                        accessibilityLabel={copy.more(item.name)}
                        onPress={() => change(item, 1)}
                        style={({ pressed }) => [styles.stepPlus, pressed && styles.pressed]}
                      >
                        <Text style={styles.stepPlusText}>+</Text>
                      </Pressable>
                    </View>
                  </View>
                </RiseIn>
              );
            })
          )}
          <Text style={[text.caption, styles.mockHint]}>{copy.mockHint}</Text>
        </View>
      </ScrollView>

      <Pressable
        accessibilityRole="button"
        accessibilityLabel={copy.addItem}
        accessibilityHint={copy.addItemHint}
        onPress={() => router.push('/discover')}
        style={({ pressed }) => [styles.fab, { bottom: clearance - 6 }, pressed && styles.pressed]}
      >
        <PlusIcon />
        <Text style={styles.fabText}>{copy.addItem}</Text>
      </Pressable>
    </SafeAreaView>
  );
}

const side = spacing.screenSide;

const badgeStyles: Record<PantryBadgeKind, { box: object; label: object }> = {
  ok: { box: { backgroundColor: roles.softFill }, label: { color: colors.forest } },
  soon: { box: { backgroundColor: roles.warnSurface }, label: { color: roles.warnText } },
  out: { box: { backgroundColor: roles.alertSurface }, label: { color: roles.alertText } },
};

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: roles.background },
  pressed: { transform: [{ scale: 0.94 }] },
  header: { backgroundColor: colors.forest },
  headerInner: { paddingHorizontal: side, paddingTop: 28, paddingBottom: 20 },
  count: {
    fontFamily: fonts.numericSemibold,
    fontSize: 13,
    letterSpacing: 1,
    textTransform: 'uppercase',
    color: colors.mint,
  },
  title: { marginTop: 4, fontFamily: fonts.display, fontSize: 32, lineHeight: 38, color: colors.white },
  chips: { gap: 8, paddingHorizontal: side, paddingTop: 16, paddingBottom: 6 },
  list: { marginTop: 8, paddingHorizontal: side, gap: 10 },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    padding: 12,
    borderRadius: 18,
    backgroundColor: colors.white,
    ...cardShadow,
  },
  rowOut: { opacity: 0.85 },
  initial: {
    width: 44,
    height: 44,
    borderRadius: 14,
    backgroundColor: roles.softFill,
    alignItems: 'center',
    justifyContent: 'center',
  },
  initialText: { fontFamily: fonts.numericSemibold, fontSize: 15, color: colors.forest },
  rowBody: { flex: 1, minWidth: 0 },
  meta: { marginTop: 3, flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: 6 },
  badge: { paddingHorizontal: 8, paddingVertical: 3, borderRadius: 8 },
  badgeText: { fontFamily: fonts.bodyBold, fontSize: 12 },
  stepper: { flexDirection: 'row', alignItems: 'center', gap: 2 },
  stepMinus: {
    width: 44,
    height: 44,
    borderRadius: 14,
    borderWidth: 1.5,
    borderColor: colors.sageDeep,
    backgroundColor: colors.white,
    alignItems: 'center',
    justifyContent: 'center',
  },
  stepMinusText: { fontFamily: fonts.body, fontSize: 22, lineHeight: 26, color: colors.forest },
  stepDisabled: { opacity: 0.4 },
  stepPlus: {
    width: 44,
    height: 44,
    borderRadius: 14,
    backgroundColor: colors.forest,
    alignItems: 'center',
    justifyContent: 'center',
  },
  stepPlusText: { fontFamily: fonts.body, fontSize: 22, lineHeight: 26, color: colors.white },
  qty: { minWidth: 52, textAlign: 'center', fontFamily: fonts.numericSemibold, fontSize: 15, color: roles.text },
  empty: { paddingVertical: 32, alignItems: 'center' },
  emptyBody: { marginTop: 6, textAlign: 'center' },
  mockHint: { marginTop: 8, textAlign: 'center' },
  fab: {
    position: 'absolute',
    right: side,
    height: 56,
    paddingHorizontal: 22,
    borderRadius: radius.button + 12,
    backgroundColor: colors.forest,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    ...cardShadow,
  },
  fabText: { fontFamily: fonts.bodyBold, fontSize: 16, color: colors.white },
});
