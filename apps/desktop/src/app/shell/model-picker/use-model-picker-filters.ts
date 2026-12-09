import { type ModelOptionProvider, randomUuid } from '@hermes/shared'
import { useStore } from '@nanostores/react'
import { type RefObject, useCallback, useMemo, useRef, useState } from 'react'

import { useI18n } from '@/i18n'
import { catalogProviderMatches } from '@/lib/model-options'
import { withCustomModels } from '@/store/custom-models'
import type { ModelFamily } from '@/store/model-visibility'

import type { ModelMenuController } from '../model-catalog-menu'

import { modelPickerCopy, type ModelPickerCopy } from './copy'

type PickerInputMethod = 'keyboard' | 'pointer' | 'touch' | 'unknown'

import {
  $recentModels,
  applyModelPickerFilters,
  DEFAULT_MODEL_PICKER_FILTER_STATE,
  type ModelPickerFilterState,
  recordRecentModel
} from './filter-state'

export const LOCAL_PROVIDER_SLUG = 'llamacpp'

export interface ModelPickerFilterController {
  changeFilterState: (next: ModelPickerFilterState, inputMethod?: PickerInputMethod) => void
  filterState: ModelPickerFilterState
  pickerCopy: ModelPickerCopy
  pickerOpenId: string
  searchRef: RefObject<HTMLInputElement | null>
}

/**
 * Portal picker filter state. The picker's main component stays a renderer:
 * state, recents and events live here.
 */
export function useModelPickerFilterState(
  portal: boolean,
  search: string,
  connectedProviderCount = 0,
  ready = true
): ModelPickerFilterController {
  const { locale } = useI18n()
  const [pickerOpenId] = useState(() => `model-picker-${randomUuid()}`)
  const searchRef = useRef<HTMLInputElement>(null)
  const [filterState, setFilterState] = useState<ModelPickerFilterState>(DEFAULT_MODEL_PICKER_FILTER_STATE)
  const filterStateRef = useRef(filterState)
  filterStateRef.current = filterState
  const changeFilterState = useCallback(
    (next: ModelPickerFilterState, inputMethod: PickerInputMethod = 'unknown') => {
      const previous = filterStateRef.current

      if (previous === next) {
        return
      }

      filterStateRef.current = next
      setFilterState(next)
    },
    [pickerOpenId]
  )

  return {
    changeFilterState,
    filterState,
    pickerCopy: modelPickerCopy(locale),
    pickerOpenId,
    searchRef,
  }
}

/** The catalog view the filter row describes: provider scope, favorites, sort. */
export function useFilteredPickerProviders({
  favoriteKeys,
  portal,
  providers,
  state
}: {
  favoriteKeys: readonly string[]
  portal: boolean
  providers: readonly ModelOptionProvider[]
  state: ModelPickerFilterState
}): readonly ModelOptionProvider[] {
  const recentModels = useStore($recentModels)

  return useMemo(
    () =>
      portal
        ? applyModelPickerFilters({
            favoriteKeys,
            providers,
            recentUses: recentModels,
            state
          })
        : providers,
    [portal, providers, favoriteKeys, recentModels, state]
  )
}


type ModelSelectController = Pick<
  ModelMenuController,
  'allowSpeed' | 'applyPreset' | 'beginSelect' | 'presetFor' | 'select'
>

/** One row's commit: variant-fast expansion, remembered presets. */
export function useSelectModelFamily({
  controller,
  defaultEffort,
  recordRecent
}: {
  controller: ModelSelectController
  defaultEffort: string
  recordRecent: boolean
}): (family: ModelFamily, provider: ModelOptionProvider) => Promise<boolean> {
  return useCallback(
    async (family, provider) => {
      const caps = provider.capabilities?.[family.id]
      const preset = controller.presetFor(provider.slug, family.id)

      // Variant-fast models (no speed param) express "fast" as a separate `-fast`
      // id, so honor the remembered preset by selecting that sibling. Param-fast
      // is applied through setOptions below instead.
      const variantFast = !(caps?.fast ?? false) && !!family.fastId
      const targetId = variantFast && preset.fast === true ? family.fastId! : family.id
      const pickToken = controller.beginSelect?.()

      if ((await controller.select(targetId, provider.slug, pickToken)) === false) {
        return false
      }

      const rememberedTier = preset.serviceTier ?? (preset.fast ? 'priority' : 'normal')

      const tier =
        rememberedTier === 'ultrafast'
          ? caps?.ultrafast
            ? 'ultrafast'
            : 'normal'
          : rememberedTier === 'priority' && caps?.fast
            ? 'priority'
            : 'normal'

      controller.applyPreset(
        {
          effort: (caps?.reasoning ?? true) ? (preset.effort ?? defaultEffort) : undefined,
          ...(controller.allowSpeed !== false ? { serviceTier: tier, fast: tier !== 'normal' } : {})
        },
        { model: family.id, provider: provider.slug },
        pickToken
      )

      if (recordRecent) {
        recordRecentModel(provider.slug, targetId)
      }

      return true
    },
    [controller, defaultEffort, recordRecent]
  )
}


/** The catalog's provider rows, custom models merged in, resolved once. */
export function usePickerProviders({
  customModels,
  localModelsShown,
  providers
}: {
  customModels: Parameters<typeof withCustomModels>[1]
  localModelsShown: boolean
  providers: readonly ModelOptionProvider[] | undefined
}): readonly ModelOptionProvider[] {
  const resolved = useMemo(
    () =>
      withCustomModels(
        providers?.filter(
          provider =>
            provider.slug.toLowerCase() !== 'moa' &&
            // Strict --local gate on native Desktop: staged local models exist
            // on disk, but without the flag the GUI doesn't offer them. The
            // Webapp has no flag and offers what the backend advertises.
            (localModelsShown || provider.slug !== LOCAL_PROVIDER_SLUG)
        ) ?? [],
        customModels
      ),
    [providers, localModelsShown, customModels]
  )

  return resolved
}

/** Custom-slug targets, current provider first; empty until a slug is typed. */
export function useCustomSlugProviders({
  currentProvider,
  customSlug,
  providers
}: {
  currentProvider: string
  customSlug: null | string
  providers: readonly ModelOptionProvider[]
}): ModelOptionProvider[] {
  return useMemo(
    () =>
      customSlug
        ? providers
            .filter(provider => (provider.models ?? []).length > 0)
            .sort(
              (a, b) =>
                Number(catalogProviderMatches(b, currentProvider)) -
                Number(catalogProviderMatches(a, currentProvider))
            )
        : [],
    [customSlug, providers, currentProvider]
  )
}
