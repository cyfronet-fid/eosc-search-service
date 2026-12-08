import { ITraining } from '@collections/data/trainings/training.model';
import { DICTIONARY_TYPE_FOR_PIPE } from '../../dictionary/dictionaryType';
import { translateDictionaryValue } from '../../dictionary/translateDictionaryValue';

/**
 * View model of the training detail page, shaped after the TrainingResource
 * profile (v6) from https://github.com/EOSC-PLATFORM/eosc-resources-model
 * (schemas/eosc-resource.schema.json + schemas/trainingresource.schema.json).
 *
 * The template reads ONLY from this model, so plugging in the backend means
 * updating `toTrainingDetailsView` (and `ITraining`), not the HTML.
 */
export interface TrainingAlternativePid {
  pid: string;
  pidSchema?: string;
}

export interface TrainingLicense {
  licenseName?: string;
  licenseURL?: string;
}

export interface TrainingScientificDomain {
  scientificDomain: string;
  scientificSubdomain?: string;
}

export interface TrainingDetailsView {
  // --- EoscResource (common part) ---
  id: string;
  name: string;
  description: string;
  url: string[];
  alternativePIDs: TrainingAlternativePid[];
  publishingDate?: string;
  type: string;
  nodePID?: string;
  resourceOwner?: string;
  publicContact: string[];

  // --- TrainingResource ---
  eoscRelatedServices: string[];
  keywords: string[];
  license?: TrainingLicense;
  accessRights?: string;
  versionDate?: string;
  targetGroups: string[];
  learningResourceTypes: string[];
  learningOutcomes: string[];
  expertiseLevel: string[];
  contentResourceTypes: string[];
  qualifications: string[];
  duration: string[];
  languages: string[];
  scientificDomains: TrainingScientificDomain[];

  // --- not in the v6 model, still available in the index ---
  providers: string[];
}

/**
 * TODO(#2060, backend): remove once the backend returns these fields.
 *
 * Fields of the v6 TrainingResource profile that the search index does not
 * provide yet. They are used ONLY when the real value is missing, so the
 * layout can be reviewed with every box filled in. Set to `false` to hide
 * the boxes for which there is no real data.
 */
export const TRAINING_DETAILS_USE_MOCKS = true;

export const TRAINING_DETAILS_MOCK: Pick<
  TrainingDetailsView,
  | 'alternativePIDs'
  | 'publishingDate'
  | 'publicContact'
  | 'eoscRelatedServices'
  | 'license'
  | 'accessRights'
  | 'scientificDomains'
> = {
  alternativePIDs: [{ pid: '10.1234/training.example', pidSchema: 'DOI' }],
  publishingDate: '2025-01-15',
  publicContact: ['training-contact@example.org'],
  eoscRelatedServices: ['21.T15999/service-example-1'],
  license: {
    licenseName: 'CC-BY-4.0',
    licenseURL: 'https://spdx.org/licenses/CC-BY-4.0.html',
  },
  accessRights: 'open',
  scientificDomains: [
    {
      scientificDomain: 'Generic',
      scientificSubdomain: 'Generic',
    },
  ],
};

const toArray = (value: unknown): string[] => {
  if (value === undefined || value === null || value === '') {
    return [];
  }
  return (Array.isArray(value) ? value : [value])
    .filter((item) => item !== undefined && item !== null && item !== '')
    .map((item) => `${item}`);
};

const orMock = <T>(value: T | undefined, mock: T): T | undefined => {
  const isEmpty =
    value === undefined ||
    value === null ||
    value === '' ||
    (Array.isArray(value) && value.length === 0);
  if (!isEmpty) {
    return value;
  }
  return TRAINING_DETAILS_USE_MOCKS ? mock : value;
};

export function formatDuration(seconds: number | null | undefined): string {
  if (!seconds || seconds <= 0) {
    return '';
  }

  const days = Math.floor(seconds / (24 * 60 * 60));
  seconds %= 24 * 60 * 60;
  const hours = Math.floor(seconds / (60 * 60));
  seconds %= 60 * 60;
  const minutes = Math.floor(seconds / 60);

  const parts: string[] = [];
  if (days > 0) {
    parts.push(`${days} day${days !== 1 ? 's' : ''}`);
  }
  if (hours > 0) {
    parts.push(`${hours} hour${hours !== 1 ? 's' : ''}`);
  }
  if (minutes > 0) {
    parts.push(`${minutes} minute${minutes !== 1 ? 's' : ''}`);
  }
  return parts.length ? parts.join(', ') : '0 minutes';
}

/**
 * Maps the current search-index document onto the v6 view model.
 * Each line notes which index field is used today; fields marked "mock"
 * need a new field from the backend.
 */
export function toTrainingDetailsView(
  training: ITraining
): TrainingDetailsView {
  const duration = formatDuration(training.duration);
  const domains = toArray(training.scientific_domains).map(
    (domain): TrainingScientificDomain => ({
      scientificDomain: `${translateDictionaryValue(
        DICTIONARY_TYPE_FOR_PIPE.TRAINING_DOMAIN,
        domain
      )}`,
    })
  );
  const licenseName = toArray(training.license)[0];

  return {
    id: training.id,
    name: toArray(training.title).join(' '), // title
    description: toArray(training.description).join(' '), // description
    url: toArray(training.url), // url
    alternativePIDs:
      orMock(undefined, TRAINING_DETAILS_MOCK.alternativePIDs) ?? [], // mock
    publishingDate: orMock(undefined, TRAINING_DETAILS_MOCK.publishingDate), // mock
    type: 'Training',
    nodePID: training.node, // node
    resourceOwner: training.resource_organisation, // resource_organisation
    publicContact: orMock(undefined, TRAINING_DETAILS_MOCK.publicContact) ?? [], // mock

    eoscRelatedServices:
      orMock(undefined, TRAINING_DETAILS_MOCK.eoscRelatedServices) ?? [], // mock
    keywords: toArray(training.keywords), // keywords
    license: orMock(
      licenseName ? { licenseName } : undefined, // license (licenseURL: mock)
      TRAINING_DETAILS_MOCK.license as TrainingLicense
    ),
    accessRights: orMock(
      training.best_access_right, // best_access_right
      TRAINING_DETAILS_MOCK.accessRights as string
    ),
    versionDate: training.publication_date, // publication_date
    targetGroups: toArray(training.target_group), // target_group
    learningResourceTypes: toArray(training.resource_type), // resource_type
    learningOutcomes: toArray(training.learning_outcomes), // learning_outcomes
    expertiseLevel: toArray(training.level_of_expertise), // level_of_expertise
    contentResourceTypes: toArray(training.content_type), // content_type
    qualifications: toArray(training.qualification), // qualification
    duration: duration ? [duration] : [], // duration (seconds)
    languages: toArray(training.language), // language
    scientificDomains:
      orMock(domains, TRAINING_DETAILS_MOCK.scientificDomains) ?? [], // scientific_domains (subdomain: mock)

    providers: toArray(training.providers), // providers
  };
}
