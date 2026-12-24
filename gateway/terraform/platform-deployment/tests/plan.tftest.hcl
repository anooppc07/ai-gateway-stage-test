# Plan test with mocked providers: the model definitions in gateway/foundry-accounts/ become a deployment,
# a backend, a registry entry and a kill switch per model. No Azure access. Fixture platform coordinates (in the
# pipeline: the GitHub environment's variables); environment dev deploys the accounts with environment: dev.
variables {
  environment          = "unused-in-stage-test" # TEST REPO ONLY: the account with the fixture models (upstream: dev)
  apim_subscription_id = "00000000-0000-0000-0000-000000000000"
  apim_resource_group  = "rg"
  apim_name            = "apim"
}

mock_provider "azurerm" {
  mock_data "azurerm_api_management" {
    defaults = {
      id          = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg/providers/Microsoft.ApiManagement/service/apim"
      name        = "apim"
      gateway_url = "https://apim.azure-api.net"
    }
  }
  mock_data "azurerm_cognitive_account" {
    defaults = {
      id       = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg/providers/Microsoft.CognitiveServices/accounts/acct"
      endpoint = "https://acct.cognitiveservices.azure.com/"
    }
  }
}

run "registers_each_model" {
  command = plan

  # gpt-5.4-mini is adopted with an import block; mock providers can't import, so the result is overridden.
  override_resource {
    target = azurerm_cognitive_deployment.model
  }

  assert {
    condition     = contains(keys(azurerm_cognitive_deployment.model), "gpt-5.4-mini")
    error_message = "gpt-5.4-mini should be deployed."
  }
  assert {
    condition     = azurerm_api_management_backend.model["gpt-5.4-mini"].url == "https://acct.cognitiveservices.azure.com/openai"
    error_message = "Backend should point at the hosting account's /openai endpoint."
  }
  assert {
    condition     = jsondecode(azurerm_api_management_named_value.registry["gpt-5.4-mini"].value).capacity_tpm == 200000
    error_message = "Registry capacity should be deployment capacity x 1000 TPM."
  }
  assert {
    condition     = azurerm_api_management_named_value.kill_switch["gpt-5.4-mini"].value == "active"
    error_message = "Kill switch starts active."
  }
}

run "catalog_page" {
  command = plan

  override_resource {
    target = azurerm_cognitive_deployment.model
  }

  assert {
    condition     = length(azurerm_api_management_product.models.description) <= 1000
    error_message = "APIM limits a product description to 1,000 characters; the catalog belongs in the Model catalog API."
  }
  assert {
    condition     = strcontains(azurerm_api_management_api.catalog.description, "| **gpt-5.4-mini**:") && strcontains(azurerm_api_management_api.catalog.description, "## gpt-5.4-mini")
    error_message = "The Model catalog API should list every model in the table and with its model card."
  }
  assert {
    condition     = !strcontains(azurerm_api_management_api.catalog.description, "\n# ")
    error_message = "Model card titles should be removed and headings moved one level down."
  }
  assert {
    condition     = azurerm_api_management_product_api.catalog.product_id == "platform-models"
    error_message = "The Model catalog API should be in the platform-models product."
  }
}
