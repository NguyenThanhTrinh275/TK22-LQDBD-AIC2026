import type { ActionQuery, ObjectCondition } from '../types/action'
import type { SearchResult, SequenceResult } from '../types/result'
import type { SearchOptions } from '../types/search'
import { postJson, requestJson } from './client'

function toObjectFilter(objects: ObjectCondition[]) {
    // count = đúng N đối tượng -> min = max = N
    return objects.map((item) =>
        item.count !== undefined
            ? { label: item.label, min_instances: item.count, max_instances: item.count }
            : { label: item.label, min_instances: item.min_instances ?? 1, max_instances: item.max_instances },
    )
}

function textOrNull(value: string) {
    const text = value.trim()
    return text === '' ? null : text
}

export function buildSearchBody(actions: ActionQuery[], options: SearchOptions) {
    const described = actions.filter((action) => action.description.trim() !== '')

    const textFilters = options.textFilters
        .split('\n')
        .map((line) => line.trim())
        .filter((line) => line !== '')
        .map((text) => ({ text, level: options.textFilterLevel }))

    const common = {
        models: options.models.length > 0 ? options.models : null,
        search_mode: options.searchMode,
        caption_weight: options.captionWeight,
        limit: options.limit,
        score_threshold: options.scoreThreshold,
        group_by_video: options.groupByVideo,
        text_filters: textFilters.length > 0 ? textFilters : null,
    }

    // Không có mô tả nào -> chỉ lọc theo OCR / lời nói / đối tượng của hành động đầu tiên
    if (described.length === 0) {
        const first = actions[0]
        return {
            ...common,
            text_queries: [],
            ocr_query: textOrNull(first.ocr),
            audio: textOrNull(first.speech),
            objects: first.objects.length > 0 ? toObjectFilter(first.objects) : null,
        }
    }

    return {
        ...common,
        text_queries: described.map((action) => ({
            text: action.description.trim(),
            ocr: textOrNull(action.ocr),
            audio: textOrNull(action.speech),
            objects: action.objects.length > 0 ? toObjectFilter(action.objects) : null,
        })),
    }
}

export type SearchResponse =
    | { kind: 'frames'; results: SearchResult[] }
    | { kind: 'sequences'; results: SequenceResult[] }

export async function searchApi(actions: ActionQuery[], options: SearchOptions): Promise<SearchResponse> {
    const body = buildSearchBody(actions, options)
    const data = await postJson<(SearchResult | SequenceResult)[]>('/search', body)

    if (body.text_queries.length > 1) {
        return { kind: 'sequences', results: data as SequenceResult[] }
    }
    return { kind: 'frames', results: data as SearchResult[] }
}

export async function getModelsApi() {
    const data = await requestJson<{ models: string[] }>('/api/models')
    // "score" chỉ là mục giữ chỗ của BE cũ
    return data.models.filter((model) => model !== 'score')
}
