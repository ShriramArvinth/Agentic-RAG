"""Service registry for fitness health checks."""
from typing import Dict
from ...core.types.checker_types import CheckFunction
from .fitness_service import (
    check_weight_loss_drugs_fitness,
    check_type_1_diabetes_fitness,
    check_epilepsy_and_seizures_fitness,
    check_gerd_fitness,
    check_migraine_fitness,
    check_prostate_cancer_fitness,
    check_psoriasis_fitness,
    check_copd_fitness,
    check_hemophilia_fitness,
    check_influenza_flu_fitness,
    check_type_2_diabetes_fitness,
)

# Registry mapping paths to check functions
fitness_checks: Dict[str, CheckFunction] = {
    "rag-agent/weight-loss-drugs": check_weight_loss_drugs_fitness,
    "rag-agent/type-1-diabetes": check_type_1_diabetes_fitness,
    "rag-agent/epilepsy-and-seizures": check_epilepsy_and_seizures_fitness,
    "rag-agent/gerd": check_gerd_fitness,
    "rag-agent/migraine": check_migraine_fitness,
    "rag-agent/prostate-cancer": check_prostate_cancer_fitness,
    "rag-agent/psoriasis": check_psoriasis_fitness,
    "rag-agent/copd": check_copd_fitness,
    "rag-agent/hemophilia": check_hemophilia_fitness,
    "rag-agent/influenza-flu": check_influenza_flu_fitness,
    "rag-agent/type-2-diabetes": check_type_2_diabetes_fitness,
}
