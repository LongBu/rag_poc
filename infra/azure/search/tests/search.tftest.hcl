mock_provider "azurerm" {
  mock_resource "azurerm_search_service" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000001/resourceGroups/private-azure-chat/providers/Microsoft.Search/searchServices/private-azure-chat-search" }
  }
}
variables {
  subscription_id     = "00000000-0000-0000-0000-000000000001"
  tenant_id           = "00000000-0000-0000-0000-000000000002"
  ingestion_object_id = "00000000-0000-0000-0000-000000000003"
  resource_group_name = "private-azure-chat"
}
run "free_keyless_service" {
  command = apply
  assert {
    condition     = azurerm_search_service.corpus.sku == "free" && !azurerm_search_service.corpus.local_authentication_enabled && azurerm_search_service.corpus.location == "eastus2" && azurerm_search_service.corpus.resource_group_name == var.resource_group_name
    error_message = "Require Free, keyless access and the explicit region/shared group."
  }
  assert {
    condition     = length(azurerm_role_assignment.ingestion) == 2 && alltrue([for r in azurerm_role_assignment.ingestion : r.scope == azurerm_search_service.corpus.id && r.principal_id == var.ingestion_object_id && r.principal_type == "User"])
    error_message = "Ingestion roles must be scoped only to this service."
  }
  assert {
    condition     = output.search_endpoint == "https://private-azure-chat-search.search.windows.net" && output.search_service_id == azurerm_search_service.corpus.id
    error_message = "Expose only non-secret service handoff."
  }
}
run "explicit_alternate_region" {
  command = plan
  variables { location = "centralus" }
  assert {
    condition     = azurerm_search_service.corpus.location == "centralus" && azurerm_search_service.corpus.sku == "free"
    error_message = "Changing region must remain explicit and never change SKU."
  }
}
run "reject_non_us_region" {
  command = plan
  variables { location = "uksouth" }
  expect_failures = [var.location]
}
run "reject_bad_ingestion_identity" {
  command = plan
  variables { ingestion_object_id = "invalid" }
  expect_failures = [var.ingestion_object_id]
}
