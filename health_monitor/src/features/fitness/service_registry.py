"""Service registry for fitness health checks."""
from typing import Dict
from ...core.types.checker_types import CheckFunction
from .fitness_service import (
    # Currently active specialties (8)
    check_weight_loss_drugs_fitness,
    check_type_1_diabetes_fitness,
    check_epilepsy_and_seizures_fitness,
    check_prostate_cancer_fitness,
    check_psoriasis_fitness,
    check_hemophilia_fitness,
    check_influenza_flu_fitness,
    check_type_2_diabetes_fitness,
    # Additional needed specialties (2)
    check_gerd_fitness,
    check_migraine_fitness,
    check_copd_fitness
)

# Registry mapping paths to check functions
fitness_checks: Dict[str, CheckFunction] = {
    # Currently active TES specialties (8)
    "rag-agent/weight-loss-drugs/fitness": check_weight_loss_drugs_fitness,
    "rag-agent/type-1-diabetes/fitness": check_type_1_diabetes_fitness,
    "rag-agent/epilepsy-and-seizures/fitness": check_epilepsy_and_seizures_fitness,
    "rag-agent/prostate-cancer/fitness": check_prostate_cancer_fitness,
    "rag-agent/psoriasis/fitness": check_psoriasis_fitness,
    "rag-agent/hemophilia/fitness": check_hemophilia_fitness,
    "rag-agent/influenza-flu/fitness": check_influenza_flu_fitness,
    "rag-agent/type-2-diabetes/fitness": check_type_2_diabetes_fitness,
    "rag-agent/gerd/fitness": check_gerd_fitness,
    "rag-agent/migraine/fitness": check_migraine_fitness,
    "rag-agent/copd/fitness": check_copd_fitness
}
